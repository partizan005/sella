from __future__ import annotations

import re
from aiohttp import web

PRODUCT_PATHS = frozenset({'/add-product', '/update-product'})
INTL_CLOTHES = frozenset({'XXS','XS','S','M','L','XL','XXL','3XL'})
RU_CLOTHES = frozenset(str(value) for value in range(38, 62, 2))


def _sizes(value):
    raw = value if isinstance(value, (list, tuple)) else str(value or '').split(',')
    result, seen = [], set()
    for item in raw[:50]:
        label = str(item or '').strip()[:50]
        key = label.casefold()
        if label and key not in seen:
            seen.add(key); result.append(label)
    return result


def _variant_sizes(value):
    if not isinstance(value, list): return []
    return [str(row.get('size') or '').strip()[:50] for row in value[:200] if isinstance(row, dict) and str(row.get('size') or '').strip()]


def validate_product_size_payload(data: dict) -> str:
    if not isinstance(data, dict): return ''
    category = str(data.get('category') or '').strip()[:50]
    extras = data.get('extra_fields') if isinstance(data.get('extra_fields'), dict) else {}
    scheme = str(extras.get('size_scheme') or '').strip()[:40]
    if not scheme:
        return ''  # compatibility: old admin clients are not silently broken
    audience = str(extras.get('audience') or '').strip()[:30]
    sizes = _sizes(data.get('sizes'))
    values = sizes + _variant_sizes(data.get('variants'))

    allowed = {
        'clothes': {'clothes_intl', 'clothes_ru', 'custom'},
        'shoes': {'shoes_eu', 'custom'},
        'accessories': {'custom'},
        'beauty': {'none'},
        'perfume': {'none'},
    }.get(category)
    if not allowed or scheme not in allowed:
        return 'Система размеров не соответствует категории товара'
    if category == 'clothes' and audience == 'kids' and scheme != 'custom':
        return 'Для детской одежды используйте собственную размерную систему'
    if scheme == 'none':
        return 'Для этой категории размеры не используются' if values else ''
    if scheme == 'custom':
        return ''
    if scheme == 'clothes_intl':
        return '' if all(value.upper() in INTL_CLOTHES for value in values) else 'Для международной одежды доступны размеры XXS–3XL'
    if scheme == 'clothes_ru':
        return '' if all(value in RU_CLOTHES for value in values) else 'Для российской системы одежды используйте размеры 38–60 с шагом 2'
    if scheme == 'shoes_eu':
        minimum, maximum = (24, 38) if audience == 'kids' else (35, 42) if audience == 'women' else (39, 46) if audience == 'men' else (35, 46)
        for value in values:
            if not re.fullmatch(r'\d{2}', value): return 'Для обуви EU используйте только обувные размеры'
            numeric = int(value)
            if numeric < minimum or numeric > maximum: return f'Для выбранного покупателя доступны размеры обуви EU {minimum}–{maximum}'
    return ''


@web.middleware
async def product_size_validation_middleware(request, handler):
    if request.method != 'POST' or request.path not in PRODUCT_PATHS:
        return await handler(request)
    try:
        data = await request.json()
    except Exception:
        return await handler(request)
    # Preserve the existing authentication boundary: invalid/anonymous requests
    # are handled by the original endpoint and never receive validation details.
    try:
        import api
        telegram_id, auth_error = api.parse_and_verify_init_data(data.get('init_data', ''))
    except Exception:
        return await handler(request)
    if auth_error or not telegram_id:
        return await handler(request)
    if request.path == '/update-product' and 'variants' not in data:
        return await handler(request)
    error = validate_product_size_payload(data)
    if error:
        return web.json_response({'ok': False, 'error': error, 'code': 'INVALID_SIZE_SCHEME'}, status=400)
    return await handler(request)
