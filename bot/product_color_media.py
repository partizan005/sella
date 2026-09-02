from __future__ import annotations


MAX_COLOR_MEDIA_KEYS = 40
MAX_COLOR_MEDIA_PHOTOS = 5


class ColorMediaShapeError(ValueError):
    pass


def normalize_color_media_shape(raw, color_options, *, reject_unknown=True):
    if not isinstance(raw, dict):
        raise ColorMediaShapeError("color_media must be an object")
    if len(raw) > MAX_COLOR_MEDIA_KEYS:
        raise ColorMediaShapeError("too many color_media keys")

    canonical = {
        str(option or "").strip().casefold(): str(option or "").strip()
        for option in (color_options or [])
        if str(option or "").strip()
    }

    result = {}
    seen_keys = set()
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

        if not isinstance(value, list):
            raise ColorMediaShapeError("color_media gallery must be an array")
        if len(value) > MAX_COLOR_MEDIA_PHOTOS:
            raise ColorMediaShapeError("too many color_media photos")

        gallery = list(dict.fromkeys(value))
        if gallery:
            result[canonical_key] = gallery

    return result
