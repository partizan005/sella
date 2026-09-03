from __future__ import annotations

import scripts.stage_product_media_final_polish_patch as base

BUYER = base.BUYER
SELLER = base.SELLER


def function_span(text: str, name: str) -> tuple[int, int]:
    marker = f"function {name}("
    function_start = text.find(marker)
    if function_start < 0:
        raise SystemExit(f"function {name}: not found")
    start = function_start
    if text[max(0, function_start - 6):function_start] == "async ":
        start = function_start - 6
    brace = text.find("{", function_start)
    if brace < 0:
        raise SystemExit(f"function {name}: opening brace not found")

    depth = 0
    quote = None
    escaped = False
    line_comment = False
    block_comment = False
    index = brace
    while index < len(text):
        char = text[index]
        nxt = text[index + 1] if index + 1 < len(text) else ""
        if line_comment:
            if char == "\n":
                line_comment = False
        elif block_comment:
            if char == "*" and nxt == "/":
                block_comment = False
                index += 1
        elif quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
        else:
            if char in {"'", '"', '`'}:
                quote = char
            elif char == "/" and nxt == "/":
                line_comment = True
                index += 1
            elif char == "/" and nxt == "*":
                block_comment = True
                index += 1
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    return start, index + 1
        index += 1
    raise SystemExit(f"function {name}: closing brace not found")


def patch_buyer(text: str) -> str:
    start, end = function_span(text, "getGeneralProductPhotos")
    body = text[start:end]
    old = """if (photos.length)
        return [...new Set(photos)];"""
    count = body.count(old)
    if count != 1:
        raise SystemExit(f"buyer general photos: expected one photos-first return, found {count}")
    new = """const cover = String(product?.photo || '').trim();
    if (photos.length || cover)
        return [...new Set([cover, ...photos].filter(Boolean))];"""
    body = body.replace(old, new, 1)
    return text[:start] + body + text[end:]


def main() -> None:
    # The canonical patch implementation delegates all function replacements
    # through this async-aware span finder for this guarded execution.
    base.function_span = function_span

    seller = SELLER.read_text(encoding="utf-8")
    buyer = BUYER.read_text(encoding="utf-8")
    patched_seller = base.patch_seller(seller)
    patched_buyer = patch_buyer(buyer)
    if patched_seller == seller:
        raise SystemExit("seller patch produced no changes")
    if patched_buyer == buyer:
        raise SystemExit("buyer patch produced no changes")
    SELLER.write_text(patched_seller, encoding="utf-8")
    BUYER.write_text(patched_buyer, encoding="utf-8")
    print("PRODUCT_MEDIA_FINAL_POLISH_PATCH_V3_OK")


if __name__ == "__main__":
    main()
