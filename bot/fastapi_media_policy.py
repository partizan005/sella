"""Framework-neutral Supabase Storage ownership checks for DZ FastAPI.

This module validates only URL shape/ownership. Upload integrity, media registry,
quotas and binary inspection remain in the dedicated media migration stage.
"""

from __future__ import annotations

import urllib.parse

from bot.fastapi_data import SUPABASE_URL


_MEDIA_STORAGE_SHAPES = {
    "product_image": ("products", "product-images", "jpg"),
    "shop_logo": ("products", "shop-logos", "png"),
    "product_video": ("product-videos", "product-videos", "mp4"),
}


def parse_storage_public_url(url: str):
    try:
        parsed = urllib.parse.urlparse(str(url or "").strip())
        base = urllib.parse.urlparse(SUPABASE_URL)
        prefix = "/storage/v1/object/public/"
        if parsed.scheme != "https" or parsed.netloc != base.netloc:
            return None
        if not parsed.path.startswith(prefix) or parsed.query or parsed.fragment:
            return None
        remainder = urllib.parse.unquote(parsed.path[len(prefix):])
        bucket, object_path = remainder.split("/", 1)
        if not bucket or not object_path or ".." in object_path.split("/"):
            return None
        return bucket, object_path
    except Exception:
        return None


def owned_media_url(url: str, seller_id, expected_kind: str | None = None) -> bool:
    parsed = parse_storage_public_url(url)
    if not parsed:
        return False
    bucket, object_path = parsed
    kinds = [expected_kind] if expected_kind else list(_MEDIA_STORAGE_SHAPES)
    seller_prefix = f"sellers/{seller_id}/"
    if not object_path.startswith(seller_prefix):
        return False
    for kind in kinds:
        shape = _MEDIA_STORAGE_SHAPES.get(str(kind or ""))
        if not shape:
            continue
        expected_bucket, folder, extension = shape
        if bucket != expected_bucket:
            continue
        expected_prefix = f"{seller_prefix}{folder}/"
        if object_path.startswith(expected_prefix) and object_path.endswith(f".{extension}"):
            return True
    return False
