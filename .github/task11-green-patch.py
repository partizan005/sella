from pathlib import Path

path = Path('webapp/js/marketplace-app.js')
source = path.read_text(encoding='utf-8')


def replace_once(old: str, new: str, label: str) -> None:
    global source
    count = source.count(old)
    if count != 1:
        raise SystemExit(f'{label}: expected exactly one anchor, found {count}')
    source = source.replace(old, new, 1)


replace_once(
    """function cloneCartSnapshot(items) {\n    return JSON.parse(JSON.stringify(Array.isArray(items) ? items : []));\n}\nfunction buildBuyNowItem(product, options) {""",
    """function cloneCartSnapshot(items) {\n    return JSON.parse(JSON.stringify(Array.isArray(items) ? items : []));\n}\nfunction resolveProductVariantDisplayImage(product, color) {\n    const mappedPhotos = getProductColorPhotos(product, color);\n    if (mappedPhotos.length)\n        return mappedPhotos[0];\n    const primary = String(product?.photo || '').trim();\n    if (primary)\n        return primary;\n    if (Array.isArray(product?.photos)) {\n        const fallback = product.photos\n            .map(value => String(value || '').trim())\n            .find(Boolean);\n        if (fallback)\n            return fallback;\n    }\n    return null;\n}\nfunction buildBuyNowItem(product, options) {""",
    'insert display image resolver',
)

replace_once(
    """        previous_price: product.previous_price ? Number(product.previous_price) : null,\n        photo: product.photo || (Array.isArray(product.photos) ? product.photos[0] : null) || null,\n        qty: 1,""",
    """        previous_price: product.previous_price ? Number(product.previous_price) : null,\n        photo: resolveProductVariantDisplayImage(product, options.color),\n        qty: 1,""",
    'buy now snapshot image',
)

replace_once(
    """        return Object.assign(Object.assign({}, item), { product_id: product.id, seller_id: product.seller_id || item.seller_id || null, name: product.name, price: Number(product.price), photo: product.photo || (Array.isArray(product.photos) ? product.photos[0] : null) || item.photo || null });""",
    """        return Object.assign(Object.assign({}, item), { product_id: product.id, seller_id: product.seller_id || item.seller_id || null, name: product.name, price: Number(product.price), photo: item.photo || product.photo || (Array.isArray(product.photos) ? product.photos[0] : null) || null });""",
    'catalog refresh preserves snapshot',
)

replace_once(
    """        item.photo = product.photo || (Array.isArray(product.photos) ? product.photos[0] : null) || item.photo || null;""",
    """        item.photo = item.photo || product.photo || (Array.isArray(product.photos) ? product.photos[0] : null) || null;""",
    'availability refresh preserves snapshot',
)

replace_once(
    """        existing.previous_price = product.previous_price ? Number(product.previous_price) : null;\n        existing.photo = product.photo || null;""",
    """        existing.previous_price = product.previous_price ? Number(product.previous_price) : null;\n        existing.photo = resolveProductVariantDisplayImage(product, color);""",
    'existing cart row selected color image',
)

replace_once(
    """            previous_price: product.previous_price ? Number(product.previous_price) : null,\n            photo: product.photo || null,\n            qty: 1,\n            size,\n            color""",
    """            previous_price: product.previous_price ? Number(product.previous_price) : null,\n            photo: resolveProductVariantDisplayImage(product, color),\n            qty: 1,\n            size,\n            color""",
    'new cart row selected color image',
)

path.write_text(source, encoding='utf-8')
print('Task 11 GREEN patch applied')
