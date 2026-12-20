#!/usr/bin/env python3
"""Permanent CI gate against unsafe innerHTML/outerHTML interpolation.

The DZ webapp builds HTML in template literals. Every dynamic value that can
reach an HTML sink must be escaped with one of the shared browser helpers
(escHtml, escapeHtml, inlineJsArg, escUrlPart, safeHttpsUrl,
safeTelegramUsername) or be a value that cannot carry markup (number, boolean,
static label, already validated HTML fragment).

This checker walks every `.innerHTML` / `.outerHTML` assignment and every
`insertAdjacentHTML` call in webapp/**, parses the rendered template literals,
and fails on raw interpolation of data values. It also runs built-in
self-tests so a broken checker cannot silently pass.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEBAPP = ROOT / "webapp"

HELPERS = (
    "escHtml",
    "escapeHtml",
    "inlineJsArg",
    "escJs",
    "escUrlPart",
    "safeHttpsUrl",
    "safeTelegramUsername",
)
HELPER_CALL = re.compile(r"^(?:" + "|".join(HELPERS) + r")\s*\(")

# Numeric / formatting functions that never return HTML markup.
NUMERIC_CALL = re.compile(
    r"^(?:Number|parseInt|parseFloat|Boolean)\s*\("
)
NUMERIC_NS_CALL = re.compile(r"^Math\.[A-Za-z_$][\w$]*\s*\(")
SAFE_METHODS = {
    "toLocaleString",
    "toFixed",
    "toLocaleDateString",
    "toLocaleTimeString",
    "toString",
}
NUMERIC_IDENTIFIERS = {
    "i",
    "j",
    "k",
    "idx",
    "index",
    "itemIndex",
    "rowIndex",
    "photoIdx",
    "catalogIndex",
    "count",
    "star",
    "stars",
}

# Verified internal, non-user-data values that are interpolated directly in
# existing templates (counters, internal CSS/state identifiers, static config
# labels, internal HTML fragments or action names built in code).
# New entries here must be justified: value is produced inside the app, never
# copied from server/user text.
INTERNAL_SAFE_EXPRESSIONS = {
    # Values verified to be produced inside the app (counters, internal CSS
    # identifiers, static config labels, HTML fragments built in code).
    # Add here only after checking the value never comes from server/user text.
}

# Same idea, but scoped to one file to avoid granting a short/generic
# expression name global trust.
INTERNAL_SAFE_BY_FILE: dict[str, set[str]] = {
    "webapp/admin.html": {
        # numeric counters from local product/analytics stats objects
        "stats.view",
        "stats.favorite",
        "stats.cart",
        "stats.order",
        "entry.views",
        "entry.carts",
        "entry.orders",
        # static labels of internally generated analytics day series
        "item.label",
        # internal admin action descriptors (label/icon/tone from local map)
        "action.icon",
        "action.tone",
        # order-status key of the local statuses map (new/processing/...)
        "key",
    },
    "webapp/js/marketplace-app.js": {
        # internal order status descriptor built by getOrderStatusMeta()
        "statusMeta.className",
        "statusMeta.icon",
        # numeric stock limit computed by getVariantAvailability()
        "availability.maxQty",
        # numeric counter passed from renderCatalogFilters caller
        "filteredCount",
        # product rating/review counts (numeric DB columns)
        "product._avgStars",
        "product._reviewCount",
        # photo rendering mode restricted to preview/cart/detail whitelist;
        # open action built internally with inlineJsArg()
        "options.mode",
        "options.openAction",
    },
    "webapp/js/dz-icons.js": set(),
}

# Functions verified to return non-HTML/internal-format text only.
VERIFIED_SAFE_FUNCTIONS = {
    # formats server-generated checkout UUID (slice + ellipsis, no user text)
    "shortCheckout",
}


class JsScan:
    """Minimal JS-aware scanner for strings, templates, comments and nesting."""

    @staticmethod
    def skip_string(src: str, i: int) -> int:
        quote = src[i]
        n = len(src)
        j = i + 1
        while j < n:
            c = src[j]
            if c == "\\":
                j += 2
                continue
            if c == quote:
                return j + 1
            j += 1
        return n

    @staticmethod
    def skip_comment(src: str, i: int) -> int:
        n = len(src)
        if src.startswith("//", i):
            end = src.find("\n", i)
            return n if end < 0 else end
        if src.startswith("/*", i):
            end = src.find("*/", i + 2)
            return n if end < 0 else end + 2
        return i

    @staticmethod
    def looks_like_regex(src: str, i: int) -> bool:
        j = i - 1
        while j >= 0 and src[j] in " \t\n\r":
            j -= 1
        if j < 0:
            return True
        prev = src[j]
        if prev in "=(:,[!&|?{};+*%^~<>":
            return True
        word = src[max(0, j - 6) : j + 1]
        return re.search(r"\b(?:return|typeof|case|in|of|new)$", word) is not None

    @staticmethod
    def skip_regex(src: str, i: int) -> int:
        n = len(src)
        j = i + 1
        in_class = False
        while j < n:
            c = src[j]
            if c == "\\":
                j += 2
                continue
            if c == "[":
                in_class = True
            elif c == "]":
                in_class = False
            elif c == "/" and not in_class:
                j += 1
                while j < n and src[j].isalpha():
                    j += 1
                return j
            elif c == "\n":
                return j
            j += 1
        return n

    @classmethod
    def skip_template(cls, src: str, i: int, on_expr=None) -> int:
        n = len(src)
        j = i + 1
        while j < n:
            c = src[j]
            if c == "\\":
                j += 2
                continue
            if c == "`":
                return j + 1
            if c == "$" and j + 1 < n and src[j + 1] == "{":
                k = j + 2
                depth = 1
                while k < n and depth > 0:
                    ch = src[k]
                    if ch in "'\"":
                        k = cls.skip_string(src, k)
                        continue
                    if ch == "`":
                        k = cls.skip_template(src, k)
                        continue
                    if ch == "/" and k + 1 < n and src[k + 1] in "/*":
                        k = cls.skip_comment(src, k)
                        continue
                    if ch == "/" and cls.looks_like_regex(src, k):
                        k = cls.skip_regex(src, k)
                        continue
                    if ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
                        if depth == 0:
                            break
                    k += 1
                expr = src[j + 2 : k]
                if on_expr is not None:
                    on_expr(expr, j + 2)
                j = k + 1
                continue
            j += 1
        return n

    @classmethod
    def read_expression(cls, src: str, i: int) -> tuple[str, int]:
        n = len(src)
        j = i
        depth = 0
        while j < n:
            c = src[j]
            if c in "'\"":
                j = cls.skip_string(src, j)
                continue
            if c == "`":
                j = cls.skip_template(src, j)
                continue
            if c == "/" and j + 1 < n and src[j + 1] in "/*":
                j = cls.skip_comment(src, j)
                continue
            if c == "/" and cls.looks_like_regex(src, j):
                j = cls.skip_regex(src, j)
                continue
            if c in "([{":
                depth += 1
            elif c in ")]}":
                if depth == 0:
                    break
                depth -= 1
            elif depth == 0 and c == ";":
                break
            elif depth == 0 and c == "\n":
                head = src[i:j].rstrip()
                tail = src[j:].lstrip()
                continues = bool(head) and head[-1] in "+-*/%?:,=|&!."
                if tail.startswith((".", "+", "?", ":", "||", "&&", "??", ")")):
                    continues = True
                if not continues:
                    break
            j += 1
        return src[i:j].strip(), j


def strip_outer_parens(expr: str) -> str:
    expr = expr.strip()
    while expr.startswith("(") and expr.endswith(")"):
        depth = 0
        balanced = True
        i = 0
        n = len(expr)
        while i < n:
            c = expr[i]
            if c in "'\"":
                i = JsScan.skip_string(expr, i)
                continue
            if c == "`":
                i = JsScan.skip_template(expr, i)
                continue
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0 and i != n - 1:
                    balanced = False
                    break
            i += 1
        if not balanced:
            break
        expr = expr[1:-1].strip()
    return expr


def find_top_level(expr: str, token: str) -> int:
    """Return index of token at nesting depth 0, or -1."""
    depth = 0
    i = 0
    n = len(expr)
    L = len(token)
    while i < n:
        c = expr[i]
        if c in "'\"":
            i = JsScan.skip_string(expr, i)
            continue
        if c == "`":
            i = JsScan.skip_template(expr, i)
            continue
        if c == "/" and JsScan.looks_like_regex(expr, i):
            i = JsScan.skip_regex(expr, i)
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif depth == 0 and expr.startswith(token, i):
            if token == "+" and (i == 0 or expr[i - 1] in "=+-*/%?!&|,:(<"):
                i += 1
                continue
            return i
        i += 1
    return -1


def split_top_level_operator(expr: str, op: str) -> list[str]:
    parts = []
    rest = expr
    while True:
        idx = find_top_level(rest, op)
        if idx < 0:
            parts.append(rest)
            return parts
        parts.append(rest[:idx])
        rest = rest[idx + len(op) :]


def _match_delim(src: str, open_idx: int) -> int:
    """Index just past the delimiter matching src[open_idx] (template-aware)."""
    pairs = {"(": ")", "[": "]", "{": "}"}
    close = pairs[src[open_idx]]
    depth = 0
    i = open_idx
    n = len(src)
    while i < n:
        c = src[i]
        if c in "'\"":
            i = JsScan.skip_string(src, i)
            continue
        if c == "`":
            i = JsScan.skip_template(src, i)
            continue
        if c == "/" and i + 1 < n and src[i + 1] in "/*":
            i = JsScan.skip_comment(src, i)
            continue
        if c == src[open_idx]:
            depth += 1
        elif c == close:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return n


def collect_non_code(src: str) -> list[tuple[int, int]]:
    """Ranges of comments and string/template text (not executable code)."""
    intervals: list[tuple[int, int]] = []
    n = len(src)

    def scan_code(start: int, end: int, stop_at_brace: bool = False) -> int:
        i = start
        depth = 0
        while i < end:
            c = src[i]
            if c in "'\"":
                j = JsScan.skip_string(src, i)
                intervals.append((i, min(j, end)))
                i = j
                continue
            if c == "/" and i + 1 < end and src[i + 1] in "/*":
                j = JsScan.skip_comment(src, i)
                intervals.append((i, min(j, end)))
                i = j
                continue
            if c == "/" and JsScan.looks_like_regex(src, i):
                j = JsScan.skip_regex(src, i)
                intervals.append((i, min(j, end)))
                i = j
                continue
            if c == "`":
                i = scan_template(i, end)
                continue
            if stop_at_brace:
                if c == "{":
                    depth += 1
                elif c == "}":
                    if depth == 0:
                        return i
                    depth -= 1
            i += 1
        return i

    def scan_template(start: int, end: int) -> int:
        j = start + 1
        text_start = start
        while j < end:
            ch = src[j]
            if ch == "\\":
                j += 2
                continue
            if ch == "`":
                intervals.append((text_start, j + 1))
                return j + 1
            if ch == "$" and j + 1 < end and src[j + 1] == "{":
                intervals.append((text_start, j))
                k = scan_code(j + 2, end, stop_at_brace=True)
                j = k + 1
                text_start = j
                continue
            j += 1
        intervals.append((text_start, end))
        return end

    scan_code(0, n)
    intervals.sort()
    merged: list[tuple[int, int]] = []
    for start, end in intervals:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


class Analyzer:
    def __init__(self, files: list[Path]):
        self.files = files
        self.sources = {p: p.read_text(encoding="utf-8", errors="replace") for p in files}
        self.var_defs: dict[Path, dict[str, list[tuple[int, str, bool]]]] = {}
        self.functions: dict[Path, dict[str, str]] = {}
        self.function_spans: dict[Path, list[tuple[int, int, str]]] = {}
        self.global_functions: dict[str, tuple[Path, str]] = {}
        self.function_cache: dict[tuple[Path, str], list[str]] = {}
        self.function_stack: set[tuple[Path, str]] = set()
        self.var_stack: set[tuple[Path, int, str]] = set()
        self.span_stack: list[tuple[int, int] | None] = []
        self.static_params_stack: list[set[str]] = []
        self.non_code: dict[Path, list[tuple[int, int]]] = {}
        for path in files:
            self.non_code[path] = collect_non_code(self.sources[path])
            self._index_file(path)

    def _is_code_pos(self, path: Path, pos: int) -> bool:
        intervals = self.non_code.get(path, [])
        lo, hi = 0, len(intervals)
        while lo < hi:
            mid = (lo + hi) // 2
            start, end = intervals[mid]
            if pos < start:
                hi = mid
            elif pos >= end:
                lo = mid + 1
            else:
                return False
        return True

    # ------------------------------------------------------------------ index
    def _index_file(self, path: Path) -> None:
        src = self.sources[path]
        vars_map: dict[str, list[tuple[int, str, bool]]] = {}
        funcs: dict[str, str] = {}
        spans: list[tuple[int, int, str]] = []
        # Functions: function name(...) { ... }
        for m in re.finditer(r"function\s+([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*\{", src):
            if not self._is_code_pos(path, m.start()):
                continue
            name = m.group(1)
            brace = m.end() - 1
            end = self._match_brace(src, brace)
            body = src[m.start() : end]
            funcs.setdefault(name, body)
            spans.append((m.start(), end, name))
        self.functions[path] = funcs
        self.function_spans[path] = spans
        for name, body in funcs.items():
            self.global_functions.setdefault(name, (path, body))
        # Variable defs: const/let/var name = expr and plain assignments.
        # Tuples are (position, rhs, declared_const).
        decl = re.compile(r"\b(const|let|var)\s+([A-Za-z_$][\w$]*)\s*=")
        for m in decl.finditer(src):
            if not self._is_code_pos(path, m.start()):
                continue
            kind = m.group(1)
            name = m.group(2)
            rhs, _ = JsScan.read_expression(src, m.end())
            vars_map.setdefault(name, []).append((m.start(), rhs, kind == "const"))
        assign = re.compile(r"(?<![.\w$])([A-Za-z_$][\w$]*)\s*(\+?=)(?![=>])")
        for m in assign.finditer(src):
            if not self._is_code_pos(path, m.start()):
                continue
            name = m.group(1)
            if name in {"const", "let", "var"}:
                continue
            # skip declaration already indexed
            prefix = src[max(0, m.start() - 12) : m.start()]
            if re.search(r"\b(?:const|let|var|function)\s+$", prefix):
                continue
            rhs, _ = JsScan.read_expression(src, m.end())
            vars_map.setdefault(name, []).append((m.start(), rhs, False))
        self.var_defs[path] = vars_map
        # Arrow functions assigned to consts: const name = (..) => expr | { .. }
        arrow = re.compile(
            r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?"
            r"(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>\s*"
        )
        for m in arrow.finditer(src):
            if not self._is_code_pos(path, m.start()):
                continue
            name = m.group(1)
            if name in funcs:
                continue
            body_start = m.end()
            if body_start < len(src) and src[body_start] == "{":
                end = self._match_brace(src, body_start)
            else:
                _, end = JsScan.read_expression(src, body_start)
            body = src[m.start() : end]
            funcs[name] = body
            spans.append((m.start(), end, name))
            self.global_functions.setdefault(name, (path, body))

    def _enclosing_span(self, path: Path, pos: int) -> tuple[int, int] | None:
        candidates = [
            (start, end)
            for start, end, _name in self.function_spans.get(path, [])
            if start <= pos < end
        ]
        if not candidates:
            return None
        return min(candidates, key=lambda span: span[1] - span[0])

    def _current_span(self) -> tuple[int, int] | None:
        return self.span_stack[-1] if self.span_stack else None

    def _resolve_defs(self, path: Path, name: str) -> list[tuple[int, str, bool]]:
        defs = self.var_defs.get(path, {}).get(name, [])
        span = self._current_span()
        if span is None:
            return defs
        spans = self.function_spans.get(path, [])
        selected = []
        for pos, rhs, is_const in defs:
            in_current = span[0] <= pos < span[1]
            in_any_function = any(start <= pos < end for start, end, _ in spans)
            if in_current or not in_any_function:
                selected.append((pos, rhs, is_const))
        return selected

    def _is_static_config_expr(self, path: Path, expr: str, _seen: set[str] | None = None) -> bool:
        """True when expr derives from a const literal array/object (static labels)."""
        expr = strip_outer_parens(expr)
        if _seen is None:
            _seen = set()
        if not expr:
            return False
        if expr.startswith("("):
            close = _match_delim(expr, 0)
            inner = expr[1 : close - 1]
            if self._is_static_config_expr(path, inner, _seen):
                return True
            expr = expr[close:].lstrip()
            if expr.startswith("."):
                expr = expr[1:].lstrip()
            # a static config array after a method call is still static config
            if not expr:
                return True
        # Unwrap common static-only transformations wrapping config literals.
        wrapped = re.match(r"^Object\.(?:entries|keys|values)\s*\(", expr)
        if wrapped:
            inner = strip_outer_parens(expr[wrapped.end() - 1 :])
            return self._is_static_config_expr(path, inner, _seen)
        root = re.match(r"^([A-Za-z_$][\w$]*)", expr)
        if not root:
            return False
        name = root.group(1)
        if name in {"Array", "String", "Number", "Boolean", "Math", "Object", "new", "JSON"}:
            return False
        if name in _seen:
            return True
        _seen = _seen | {name}
        defs = self._resolve_defs(path, name)
        if not defs:
            return False
        for _pos, rhs, is_const in defs:
            r = rhs.strip()
            if not is_const:
                return False
            literal = re.match(r"^(?:Object\.freeze\s*\(\s*)?[\[{]", r)
            if not literal:
                if re.match(r"^[A-Za-z_$][\w$]*$", r):
                    # alias to another const
                    if r != name and self._is_static_config_expr(path, r, _seen):
                        continue
                # derived expression (e.g. CONST.filter(...) / CONST[...] || [])
                if re.match(r"^[A-Za-z_$][\w$]*\s*(?:\.|\[|\s*\|\|)", r) or r.startswith("("):
                    if self._is_static_config_expr(path, r, _seen):
                        continue
                return False
        return True

    @staticmethod
    def _match_brace(src: str, open_idx: int) -> int:
        depth = 0
        i = open_idx
        n = len(src)
        while i < n:
            c = src[i]
            if c in "'\"":
                i = JsScan.skip_string(src, i)
                continue
            if c == "`":
                i = JsScan.skip_template(src, i)
                continue
            if c == "/" and i + 1 < n and src[i + 1] in "/*":
                i = JsScan.skip_comment(src, i)
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return i + 1
            i += 1
        return n

    # --------------------------------------------------------------- analysis
    def check_sink_rhs(self, path: Path, rhs: str, line: int) -> list[str]:
        problems: list[str] = []
        self._check_html(path, rhs, line, problems)
        return problems

    def _problem(self, path: Path, line: int, msg: str, expr: str) -> None:
        text = expr.replace("\n", " ").strip()
        if len(text) > 140:
            text = text[:137] + "..."
        self.problems.append(f"{path.relative_to(ROOT)}:{line}: {msg}: ${{{text}}}")

    def _check_html(self, path: Path, expr: str, line: int, problems: list[str]) -> None:
        expr = strip_outer_parens(expr)
        if not expr:
            return
        # template literal whole expression
        if expr.startswith("`"):
            end = JsScan.skip_template(expr, 0)
            if end == len(expr):
                JsScan.skip_template(
                    expr,
                    0,
                    on_expr=lambda sub, _pos: self._check_value(path, sub, line, problems),
                )
                return
        for op in ("||", "??"):
            parts = split_top_level_operator(expr, op)
            if len(parts) > 1:
                for part in parts:
                    self._check_html(path, part, line, problems)
                return
        plus_parts = split_top_level_operator(expr, "+")
        if len(plus_parts) > 1:
            for part in plus_parts:
                self._check_html(path, part, line, problems)
            return
        q = find_top_level(expr, "?")
        if q >= 0:
            rest = expr[q + 1 :]
            colon = self._find_matching_colon(rest)
            if colon >= 0:
                self._check_html(path, rest[:colon], line, problems)
                self._check_html(path, rest[colon + 1 :], line, problems)
                return
        if find_top_level(expr, "&&") >= 0:
            idx = find_top_level(expr, "&&")
            self._check_html(path, expr[idx + 2 :], line, problems)
            return
        if self._is_literal(expr):
            return
        if HELPER_CALL.match(expr):
            return
        # array literal of HTML strings joined later, or plain array
        if expr.startswith("[") and find_top_level(expr, "]") == len(expr) - 1:
            return
        # function call / method chain
        if self._is_call_like(expr):
            self._check_call_as_html(path, expr, line, problems)
            return
        # variable or member chain
        self._check_identifier(path, expr, line, problems, html_context=True)

    def _check_value(self, path: Path, expr: str, line: int, problems: list[str]) -> None:
        expr = strip_outer_parens(expr)
        if not expr:
            return
        if self._is_literal(expr):
            return
        if expr.startswith("`"):
            end = JsScan.skip_template(expr, 0)
            if end == len(expr):
                JsScan.skip_template(
                    expr,
                    0,
                    on_expr=lambda sub, _pos: self._check_value(path, sub, line, problems),
                )
                return
        normalized_plain = re.sub(r"\s+", " ", expr).strip()
        # numeric collection/string sizes never return markup
        if normalized_plain.endswith((".length", ".size")):
            return
        if normalized_plain in NUMERIC_IDENTIFIERS:
            return
        if HELPER_CALL.match(expr):
            return
        # ternary: condition only chooses branch, branches are inserted values
        q = find_top_level(expr, "?")
        if q >= 0:
            rest = expr[q + 1 :]
            colon = self._find_matching_colon(rest)
            if colon >= 0:
                self._check_value(path, rest[:colon], line, problems)
                self._check_value(path, rest[colon + 1 :], line, problems)
                return
        # logical: && right side inserted; || and ?? both sides inserted
        for op in ("||", "??"):
            parts = split_top_level_operator(expr, op)
            if len(parts) > 1:
                for part in parts:
                    self._check_value(path, part, line, problems)
                return
        amp = find_top_level(expr, "&&")
        if amp >= 0:
            self._check_value(path, expr[amp + 2 :], line, problems)
            return
        # negation / comparison / boolean operators yield boolean or selector
        if re.fullmatch(r"!.*", expr) and find_top_level(expr, "!") == 0:
            return
        for cmp_op in ("===", "!==", "==", "!=", ">=", "<=", ">", "<"):
            if find_top_level(expr, cmp_op) >= 0:
                return
        # arithmetic on numbers only
        if self._is_numeric_expression(expr):
            return
        plus_parts = split_top_level_operator(expr, "+")
        if len(plus_parts) > 1:
            for part in plus_parts:
                self._check_value(path, part, line, problems)
            return
        if self._is_call_like(expr):
            self._check_call_as_value(path, expr, line, problems)
            return
        normalized = re.sub(r"\s+", " ", expr).strip()
        if self._is_internal_safe(path, normalized):
            return
        if normalized.endswith(".length"):
            return
        self._check_identifier(path, expr, line, problems, html_context=False)

    @staticmethod
    def _is_literal(expr: str) -> bool:
        expr = expr.strip()
        if re.fullmatch(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"", expr, re.S):
            return True
        if re.fullmatch(r"-?\d+(?:\.\d+)?", expr):
            return True
        if expr in {"true", "false", "null", "undefined", "Infinity", "NaN"}:
            return True
        return False

    @staticmethod
    def _is_numeric_expression(expr: str) -> bool:
        expr = expr.strip()
        if NUMERIC_CALL.match(expr) and expr.endswith(")"):
            return True
        if NUMERIC_NS_CALL.match(expr) and expr.endswith(")"):
            return True
        if not re.fullmatch(r"[\w$.\[\]()\s+\-*/%,:]+", expr):
            return False
        if not re.search(r"[+\-*/%]", expr):
            return False
        # A bare concatenation of two identifiers (e.g. a + b) could be raw
        # text; require an explicit numeric operand or a non-plus arithmetic
        # operator before trusting the expression as a number.
        has_numeric_operand = re.search(r"(?:^|[\s(])(?:-?\d+(?:\.\d+)?)(?:$|[\s)])", expr) is not None
        has_other_arithmetic = re.search(r"[*/%]|(?<![+\-])-(?!-)", expr) is not None
        calls = re.findall(r"([A-Za-z_$][\w$.]*)\s*\(", expr)
        allowed = {
            "Number",
            "parseInt",
            "parseFloat",
            "Math.round",
            "Math.max",
            "Math.min",
            "Math.floor",
            "Math.ceil",
        }
        if not all(c in allowed for c in calls):
            return False
        if not (has_numeric_operand or has_other_arithmetic):
            return False
        # identifiers in arithmetic must be index-like or .length / typed values
        stripped = re.sub(r"[\w$.\[\]]*\.\s*(?:length|size)\b", "0", expr)
        idents = re.findall(r"(?<![.\w$])[A-Za-z_$][\w$]*", stripped)
        numeric_names = {
            "i", "j", "k", "idx", "index", "rowIndex", "itemIndex", "catalogIndex",
            "photoIdx", "count", "total", "sum", "step", "page", "limit",
            "offset", "Number", "parseInt", "parseFloat", "Math",
        }
        return all(x in numeric_names for x in idents)

    @staticmethod
    def _find_matching_colon(rest: str) -> int:
        depth_q = 0
        i = 0
        n = len(rest)
        depth = 0
        while i < n:
            c = rest[i]
            if c in "'\"":
                i = JsScan.skip_string(rest, i)
                continue
            if c == "`":
                i = JsScan.skip_template(rest, i)
                continue
            if c in "([{":
                depth += 1
            elif c in ")]}":
                depth -= 1
            elif depth == 0:
                if rest.startswith("?", i):
                    depth_q += 1
                elif c == "?":
                    depth_q += 1
                elif c == ":":
                    if depth_q == 0:
                        return i
                    depth_q -= 1
            i += 1
        return -1

    @staticmethod
    def _is_call_like(expr: str) -> bool:
        expr = expr.strip()
        if re.match(r"^new\s+[A-Za-z_$][\w$.]*\s*\(", expr):
            return True
        if re.match(r"^[A-Za-z_$][\w$.]*\s*\(", expr):
            return True
        if re.match(r"^[A-Za-z_$][\w$]*\s*\[[^\]]*\]\s*\.\s*[A-Za-z_$][\w$]*\s*\(", expr):
            return True
        if re.search(r"\)\s*\.\s*[A-Za-z_$][\w$]*\s*\(", expr):
            return True
        if re.search(r"\.\s*[A-Za-z_$][\w$]*\s*\(", expr):
            # member access followed by call, e.g. obj.method(...) or
            # obj.items.map(...) - property-only chains like stats.view do
            # not match because there is no "(" after the final property.
            for m in re.finditer(r"\.\s*[A-Za-z_$][\w$]*\s*\(", expr):
                return True
        return False

    def _check_call_as_value(self, path: Path, expr: str, line: int, problems: list[str]) -> None:
        expr = strip_outer_parens(expr)
        # helper or numeric calls
        if HELPER_CALL.match(expr):
            return
        if NUMERIC_CALL.match(expr) or NUMERIC_NS_CALL.match(expr):
            return
        # Date / Intl formatting values cannot carry markup
        if re.match(r"^new\s+Date\s*\(", expr):
            return
        if re.match(r"^new\s+Intl\.NumberFormat\s*\(", expr) and re.search(r"\.\s*format\s*\(", expr):
            return
        # Array.from({length: n}, cb) builds HTML via callback; inspect the callback
        if re.match(r"^Array\.from\s*\(", expr):
            self._check_map_callback(path, expr, line, problems)
            return
        # index-lookup methods always return a number
        if re.search(r"\.\s*(?:findIndex|indexOf|lastIndexOf)\s*\(", expr):
            return
        # numeric reduction (no strings/templates means sum/product of numbers)
        if re.search(r"\.\s*reduce\s*\(", expr) and not any(q in expr for q in ("`", "'", '"')):
            return
        # .map(escapeHtml).join(...) style
        if re.search(r"\.\s*map\s*\(\s*(?:" + "|".join(HELPERS) + r")\s*\)", expr):
            return
        # top-level .join(...) chain: analyze the receiver (array producer)
        join_m = re.search(r"\.\s*join\s*\(", expr)
        if join_m and self._matching_paren(expr, join_m.end() - 1) == len(expr) - 1:
            receiver = expr[: join_m.start()].strip()
            if receiver.endswith(")"):
                self._check_call_as_value(path, receiver, line, problems)
            else:
                self._check_map_callback(path, expr, line, problems)
            return
        # method chains ending with numeric formatting
        m_end = re.search(r"\.\s*([A-Za-z_$][\w$]*)\s*\([^()]*\)\s*$", expr)
        if m_end and m_end.group(1) in SAFE_METHODS:
            return
        # local function call
        call = re.match(r"^([A-Za-z_$][\w$]*)\s*\(", expr)
        if call:
            name = call.group(1)
            if name in ("String", "Number", "Boolean"):
                if expr.startswith("String"):
                    # String(x) does not escape HTML; check its argument
                    inner = expr[call.end() : -1] if expr.endswith(")") else expr[call.end() :]
                    self._check_value(path, inner, line, problems)
                return
            if name == "Array":
                if re.match(r"^Array\.from\s*\(", expr):
                    self._check_map_callback(path, expr, line, problems)
                return
            if self._check_named_function(path, name, problems, line):
                return
            self._problem(path, line, f"unverified function call in HTML interpolation ({name})", expr)
            return
        # map over values and join (receiver is not a parenthesised call)
        if re.search(r"\.\s*map\s*\(", expr):
            self._check_map_callback(path, expr, line, problems)
            return
        # generic method call on a receiver, e.g. x.join(''), x.trim(), x.replace(...)
        method = re.search(r"\.\s*([A-Za-z_$][\w$]*)\s*\(", expr)
        if method:
            mname = method.group(1)
            if mname in SAFE_METHODS:
                return
            if mname in {"join", "slice", "trim", "replace", "replaceAll", "split"}:
                receiver = expr[: method.start()]
                self._check_value(path, receiver, line, problems)
                # replacement arguments may inject text as well
                arg_start = method.end() - 1
                arg_end = self._matching_paren(expr, arg_start)
                args = expr[arg_start + 1 : arg_end]
                for arg in self._split_args(args):
                    arg = arg.strip()
                    if not arg or self._is_literal(arg) or arg.startswith("/"):
                        continue
                    self._check_value(path, arg, line, problems)
                return
            if mname in {"filter", "reduce", "some", "every", "find"}:
                return
        # constructor calls / local method unknown
        self._problem(path, line, "unverified call in HTML interpolation", expr)

    @staticmethod
    def _split_args(args: str) -> list[str]:
        parts = []
        rest = args
        while True:
            idx = find_top_level(rest, ",")
            if idx < 0:
                parts.append(rest)
                return parts
            parts.append(rest[:idx])
            rest = rest[idx + 1 :]

    def _check_call_as_html(self, path: Path, expr: str, line: int, problems: list[str]) -> None:
        self._check_call_as_value(path, expr, line, problems)

    def _check_map_callback(self, path: Path, expr: str, line: int, problems: list[str]) -> None:
        # find .map( / Array.from( argument and analyze the callback body
        m = re.search(r"\.\s*map\s*\(", expr)
        if m:
            receiver = expr[: m.start()].strip()
            static_source = self._is_static_config_expr(path, receiver)
            arg_start = m.end()
            arg_end = self._matching_paren(expr, arg_start - 1)
            arg = expr[arg_start:arg_end].strip()
            self._analyze_callback(path, arg, line, problems, static_source=static_source)
            return
        m = re.search(r"Array\.from\s*\(", expr)
        if m:
            arg_start = m.end()
            arg_end = self._matching_paren(expr, arg_start - 1)
            arg = expr[arg_start:arg_end]
            # second argument callback after top-level comma
            idx = find_top_level(arg, ",")
            if idx >= 0:
                self._analyze_callback(path, arg[idx + 1 :].strip(), line, problems)
            return

    def _analyze_callback(
        self, path: Path, arg: str, line: int, problems: list[str], static_source: bool = False
    ) -> None:
        arg = arg.strip()
        if re.fullmatch(r"[A-Za-z_$][\w$]*", arg):
            self._check_named_function(path, arg, problems, line)
            return
        # arrow function: (...) => body
        arrow = arg.find("=>")
        param_block = ""
        if arrow >= 0:
            param_block = arg[:arrow].strip()
            body = arg[arrow + 2 :].strip()
        elif arg.startswith("function"):
            brace = arg.find("{")
            param_block = arg[: arg.find("{")] if brace >= 0 else ""
            body = arg[brace:] if brace >= 0 else ""
        else:
            self._problem(path, line, "unverified map callback in HTML", arg)
            return
        static_params: set[str] = set()
        if static_source:
            for ident in re.findall(r"[A-Za-z_$][\w$]*", param_block):
                if ident not in {"async", "function"}:
                    static_params.add(ident)
        self.static_params_stack.append(static_params)
        try:
            if body.startswith("{"):
                brace_end = self._matching_brace(body, 0)
                body = body[:brace_end]
                for ret in self._find_returns(body):
                    self._check_value(path, ret, line, problems)
            elif body:
                self._check_value(path, body, line, problems)
        finally:
            self.static_params_stack.pop()

    @staticmethod
    def _matching_paren(s: str, open_idx: int) -> int:
        depth = 0
        i = open_idx
        n = len(s)
        while i < n:
            c = s[i]
            if c in "'\"":
                i = JsScan.skip_string(s, i)
                continue
            if c == "`":
                i = JsScan.skip_template(s, i)
                continue
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return i
            i += 1
        return n

    @staticmethod
    def _matching_brace(s: str, open_idx: int) -> int:
        depth = 0
        i = open_idx
        n = len(s)
        while i < n:
            c = s[i]
            if c in "'\"":
                i = JsScan.skip_string(s, i)
                continue
            if c == "`":
                i = JsScan.skip_template(s, i)
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return i
            i += 1
        return n - 1

    @staticmethod
    def _find_returns(body: str) -> list[str]:
        returns = []
        i = 0
        n = len(body)
        while i < n:
            c = body[i]
            if c in "'\"":
                i = JsScan.skip_string(body, i)
                continue
            if c == "`":
                i = JsScan.skip_template(body, i)
                continue
            if c == "/" and i + 1 < n and body[i + 1] in "/*":
                i = JsScan.skip_comment(body, i)
                continue
            m = re.match(r"return\b", body[i:])
            if m:
                rhs, _ = JsScan.read_expression(body, i + m.end())
                returns.append(rhs)
                i += m.end()
                continue
            i += 1
        return returns

    def _check_named_function(self, path: Path, name: str, problems: list[str], line: int) -> bool:
        """Analyze a locally defined function used as HTML/value producer.

        Returns True if function resolved (safe or problems recorded inside).
        """
        if name in HELPERS:
            return True
        if name in ("Number", "parseInt", "parseFloat", "Boolean", "Math", "Array", "Object"):
            return True
        if name in VERIFIED_SAFE_FUNCTIONS:
            return True
        entry = None
        if name in self.functions.get(path, {}):
            entry = (path, name)
        elif name in self.global_functions:
            entry = (self.global_functions[name][0], name)
        if entry is None:
            return False
        key = entry
        if key in self.function_cache:
            for p in self.function_cache[key]:
                problems.append(p)
            return True
        if key in self.function_stack:
            return True
        self.function_stack.add(key)
        fpath, fname = key
        body = self.functions.get(fpath, {}).get(fname)
        if body is None:
            body = self.global_functions[fname][1]
        inner: list[str] = []
        base_line = self._line_of_function(fpath, fname)
        func_span = None
        for start, end, span_name in self.function_spans.get(fpath, []):
            if span_name == fname:
                func_span = (start, end)
                break
        self.span_stack.append(func_span)
        try:
            returns = self._find_returns(body)
            if not returns:
                arrow = re.search(r"=>\s*", body)
                if arrow:
                    tail = body[arrow.end() :].strip()
                    if tail and not tail.startswith("{"):
                        returns = [tail]
            for ret in returns:
                self._check_value(fpath, ret, base_line, inner)
        finally:
            self.span_stack.pop()
        self.function_stack.discard(key)
        self.function_cache[key] = inner
        problems.extend(inner)
        return True

    def _line_of_function(self, path: Path, name: str) -> int:
        for start, _end, span_name in self.function_spans.get(path, []):
            if span_name == name:
                return self.sources[path][:start].count("\n") + 1
        return 1

    def _check_identifier(self, path: Path, expr: str, line: int, problems: list[str], html_context: bool) -> None:
        expr = strip_outer_parens(expr)
        normalized = re.sub(r"\s+", " ", expr).strip()
        if self._is_internal_safe(path, normalized):
            return
        static_params = self.static_params_stack[-1] if self.static_params_stack else set()
        root_match = re.match(r"^([A-Za-z_$][\w$]*)(?:\s*\.|\[|$)", normalized)
        if root_match and root_match.group(1) in static_params:
            # value produced by mapping over a static config/literal collection
            return
        if not re.fullmatch(r"[A-Za-z_$][\w$]*", expr):
            if normalized.endswith(".length"):
                return
            # property/index lookup into a static config object, e.g. labels.tab
            if re.match(r"^[A-Za-z_$][\w$]*\s*(?:\.\s*[A-Za-z_$][\w$]*|\[[^\]]*\])+$", normalized):
                if self._is_static_config_expr(path, normalized):
                    return
            self._problem(path, line, "raw interpolation", expr)
            return
        defs = self._resolve_defs(path, expr)
        if not defs:
            if self._is_internal_safe(path, expr):
                return
            self._problem(path, line, f"unresolved raw interpolation ({expr})", expr)
            return
        key = (path, line, expr)
        if key in self.var_stack:
            return
        self.var_stack.add(key)
        inner: list[str] = []
        for pos, rhs, _is_const in defs:
            self.span_stack.append(self._enclosing_span(path, pos))
            try:
                if html_context:
                    self._check_html(path, rhs, line, inner)
                else:
                    self._check_value(path, rhs, line, inner)
            finally:
                self.span_stack.pop()
        self.var_stack.discard(key)
        problems.extend(inner)

    def _is_internal_safe(self, path: Path, normalized: str) -> bool:
        if normalized in INTERNAL_SAFE_EXPRESSIONS:
            return True
        try:
            rel = path.resolve().relative_to(ROOT).as_posix()
        except ValueError:
            rel = path.name
        return normalized in INTERNAL_SAFE_BY_FILE.get(rel, set())

    # ---------------------------------------------------------------- run all
    def run(self) -> list[str]:
        self.problems: list[str] = []
        for path in self.files:
            src = self.sources[path]
            # locate sinks outside strings/comments/templates
            i = 0
            n = len(src)
            while i < n:
                c = src[i]
                if c in "'\"":
                    i = JsScan.skip_string(src, i)
                    continue
                if c == "`":
                    i = JsScan.skip_template(src, i)
                    continue
                if c == "/" and i + 1 < n and src[i + 1] in "/*":
                    i = JsScan.skip_comment(src, i)
                    continue
                m = re.match(r"\.\s*(innerHTML|outerHTML)\s*(\+?=)", src[i:])
                if m:
                    rhs, end = JsScan.read_expression(src, i + m.end())
                    line = src[: i + m.end()].count("\n") + 1
                    self.span_stack.append(self._enclosing_span(path, i))
                    try:
                        self._check_html(path, rhs, line, self.problems)
                    finally:
                        self.span_stack.pop()
                    i = end
                    continue
                m = re.match(r"\.\s*insertAdjacentHTML\s*\(", src[i:])
                if m:
                    start = i + m.end() - 1
                    end = self._matching_paren(src, start)
                    args = src[start + 1 : end]
                    comma = find_top_level(args, ",")
                    if comma >= 0:
                        rhs = args[comma + 1 :].strip()
                        line = src[:start].count("\n") + 1
                        self.span_stack.append(self._enclosing_span(path, i))
                        try:
                            self._check_html(path, rhs, line, self.problems)
                        finally:
                            self.span_stack.pop()
                    i = end + 1
                    continue
                i += 1
        return self.problems


def collect_files() -> list[Path]:
    return sorted(
        p
        for p in WEBAPP.rglob("*")
        if p.is_file() and p.suffix.lower() in {".js", ".html"}
    )


def run_self_tests() -> None:
    cases = [
        # (snippet, expected_safe)
        ("el.innerHTML = `<div>${escHtml(product.name)}</div>`;", True),
        ("el.innerHTML = `<div>${escapeHtml(name)}</div>`;", True),
        ("el.innerHTML = `<img src=\"${safeHttpsUrl(url)}\" alt=\"${escHtml(alt)}\">`;", True),
        ("el.innerHTML = `<button onclick=\"open(${inlineJsArg(id)})\">x</button>`;", True),
        ("el.innerHTML = `<span>${Number(item.price || 0).toLocaleString('ru-RU')} ₽</span>`;", True),
        ("el.innerHTML = `<span class=\"${active ? 'on' : ''}\">${i + 1}</span>`;", True),
        ("el.innerHTML = `<div>${cond ? `<b>${escHtml(title)}</b>` : ''}</div>`;", True),
        ("el.innerHTML = '<div class=\"empty\">Нет данных</div>';", True),
        ("el.innerHTML = rows.map(r => `<tr><td>${escHtml(r.name)}</td></tr>`).join('');", True),
        # unsafe
        ("el.innerHTML = `<div>${product.name}</div>`;", False),
        ("el.innerHTML = `<div>${name}</div>`;", False),
        ("el.innerHTML = rawHtml;", False),
        ("el.innerHTML += '<b>' + userText + '</b>';", False),
        ("el.innerHTML = `<img src=\"${photoUrl}\">`;", False),
        ("el.innerHTML = `<div>${cond ? `<b>${title}</b>` : ''}</div>`;", False),
        ("el.innerHTML = rows.map(r => `<td>${r.name}</td>`).join('');", False),
        ("el.innerHTML = `<div>${String(value)}</div>`;", False),
        ("el.insertAdjacentHTML('beforeend', `<span>${label}</span>`);", False),
    ]
    import tempfile

    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_root = Path(tmp)
        for idx, (snippet, expected_safe) in enumerate(cases):
            fake = tmp_root / f"case_{idx}.js"
            fake.write_text("function t(el, product, name, url, alt, id, item, active, i, cond, title, rows, rawHtml, userText, photoUrl, value, label) {\n" + snippet + "\n}\n", encoding="utf-8")
            analyzer = Analyzer([fake])
            # analyzer paths are relative to ROOT in messages; patch relative_to fallback
            orig_problem = analyzer._problem

            def _problem(path, line, msg, expr, _orig=orig_problem, _a=analyzer):
                text = expr.replace("\n", " ").strip()
                if len(text) > 140:
                    text = text[:137] + "..."
                try:
                    rel = path.relative_to(ROOT)
                except ValueError:
                    rel = path.name
                _a.problems.append(f"{rel}:{line}: {msg}: ${{{text}}}")

            analyzer._problem = _problem  # type: ignore[method-assign]
            problems = analyzer.run()
            actual_safe = not problems
            if actual_safe != expected_safe:
                failures.append(f"self-test case {idx}: expected safe={expected_safe}, got problems={problems} for {snippet}")
    if failures:
        raise SystemExit("innerhtml safety checker self-test failed:\n" + "\n".join(failures))


def main() -> int:
    run_self_tests()
    analyzer = Analyzer(collect_files())
    problems = analyzer.run()
    if problems:
        print("INNER_HTML_SAFETY_REGRESSION_FAILED:")
        for problem in problems:
            print(" -", problem)
        return 1
    print(
        "INNER_HTML_SAFETY_REGRESSION_OK: all innerHTML/outerHTML/insertAdjacentHTML "
        "interpolations are escaped or verified internal values; checker self-tests passed."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
