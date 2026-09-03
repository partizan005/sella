from __future__ import annotations

from scripts.stage_product_media_final_polish_patch import (
    BUYER,
    SELLER,
    function_span,
    patch_seller,
)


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
    seller = SELLER.read_text(encoding="utf-8")
    buyer = BUYER.read_text(encoding="utf-8")
    patched_seller = patch_seller(seller)
    patched_buyer = patch_buyer(buyer)
    if patched_seller == seller:
        raise SystemExit("seller patch produced no changes")
    if patched_buyer == buyer:
        raise SystemExit("buyer patch produced no changes")
    SELLER.write_text(patched_seller, encoding="utf-8")
    BUYER.write_text(patched_buyer, encoding="utf-8")
    print("PRODUCT_MEDIA_FINAL_POLISH_PATCH_V2_OK")


if __name__ == "__main__":
    main()
