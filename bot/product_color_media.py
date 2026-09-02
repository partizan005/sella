from __future__ import annotations


MAX_COLOR_MEDIA_KEYS = 40
MAX_COLOR_MEDIA_PHOTOS = 5


class ColorMediaShapeError(ValueError):
    pass


def _canonical_color_lookup(color_options):
    return {
        str(option or "").strip().casefold(): str(option or "").strip()
        for option in (color_options or [])
        if str(option or "").strip()
    }


def _normalize_gallery(value, *, strict: bool) -> list[str]:
    if not isinstance(value, list):
        if strict:
            raise ColorMediaShapeError("color_media gallery must be an array")
        return []
    if strict and len(value) > MAX_COLOR_MEDIA_PHOTOS:
        raise ColorMediaShapeError("too many color_media photos")

    result: list[str] = []
    for raw_url in value:
        if not isinstance(raw_url, str):
            if strict:
                raise ColorMediaShapeError("color_media photo must be a string")
            continue
        url = raw_url.strip()
        if not url or url in result:
            continue
        result.append(url)
        if not strict and len(result) >= MAX_COLOR_MEDIA_PHOTOS:
            break
    return result


def normalize_color_media_shape(raw, color_options, *, reject_unknown=True):
    if not isinstance(raw, dict):
        raise ColorMediaShapeError("color_media must be an object")
    if len(raw) > MAX_COLOR_MEDIA_KEYS:
        raise ColorMediaShapeError("too many color_media keys")

    canonical = _canonical_color_lookup(color_options)
    result: dict[str, list[str]] = {}
    seen_keys: set[str] = set()

    for key, value in raw.items():
        folded_key = str(key or "").strip().casefold()
        if folded_key in seen_keys:
            raise ColorMediaShapeError("duplicate color_media key")
        seen_keys.add(folded_key)

        canonical_key = canonical.get(folded_key)
        if canonical_key is None:
            if reject_unknown:
                raise ColorMediaShapeError("unknown color_media key")
            continue

        gallery = _normalize_gallery(value, strict=True)
        if gallery:
            result[canonical_key] = gallery

    return result


def sanitize_stored_color_media(raw, color_options):
    if not isinstance(raw, dict):
        return {}

    canonical = _canonical_color_lookup(color_options)
    result: dict[str, list[str]] = {}
    seen_keys: set[str] = set()

    for key, value in raw.items():
        folded_key = str(key or "").strip().casefold()
        if not folded_key or folded_key in seen_keys:
            continue
        seen_keys.add(folded_key)

        canonical_key = canonical.get(folded_key)
        if canonical_key is None:
            continue

        gallery = _normalize_gallery(value, strict=False)
        if gallery:
            result[canonical_key] = gallery
        if len(result) >= MAX_COLOR_MEDIA_KEYS:
            break

    return result


def iter_color_media_urls(raw):
    if not isinstance(raw, dict):
        return

    seen: set[str] = set()
    for value in raw.values():
        if not isinstance(value, list):
            continue
        for raw_url in value:
            if not isinstance(raw_url, str):
                continue
            url = raw_url.strip()
            if not url or url in seen:
                continue
            seen.add(url)
            yield url
