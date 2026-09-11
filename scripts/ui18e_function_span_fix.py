from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / 'scripts/ui18e_retire_legacy_home_patch.py'
text = path.read_text(encoding='utf-8')
old = """    brace = text.find('{', start)
    if brace < 0:
        raise RuntimeError(f'function {name}: opening brace missing')
"""
new = """    # Find the function body only after the complete parameter list. Some
    # declarations use object defaults (for example options = {}), so the first
    # brace after the function name is not necessarily the body brace.
    paren = start + len(marker) - 1
    depth_paren = 0
    quote_paren = None
    escape_paren = False
    param_end = -1
    j = paren
    while j < len(text):
        ch = text[j]
        if quote_paren:
            if escape_paren:
                escape_paren = False
            elif ch == '\\\\':
                escape_paren = True
            elif ch == quote_paren:
                quote_paren = None
            j += 1
            continue
        if ch in (\"'\", '\"', '`'):
            quote_paren = ch
            j += 1
            continue
        if ch == '(':
            depth_paren += 1
        elif ch == ')':
            depth_paren -= 1
            if depth_paren == 0:
                param_end = j
                break
        j += 1
    if param_end < 0:
        raise RuntimeError(f'function {name}: closing parameter parenthesis missing')
    brace = text.find('{', param_end + 1)
    if brace < 0:
        raise RuntimeError(f'function {name}: opening brace missing')
"""
if text.count(old) != 1:
    raise SystemExit('UI18E function_span fixer: expected source fragment once')
path.write_text(text.replace(old, new, 1), encoding='utf-8')
print('UI18E_PASS::function-span-parser-fix')
