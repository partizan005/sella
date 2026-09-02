from __future__ import annotations


def normalize_color_media_shape(raw, color_options, *, reject_unknown=True):
    canonical = {
        str(option or "").strip().casefold(): str(option or "").strip()
        for option in (color_options or [])
        if str(option or "").strip()
    }
    return {
        canonical[str(key or "").strip().casefold()]: list(value)
        for key, value in raw.items()
    }
