from pathlib import Path

MARKETPLACE = Path('webapp/js/marketplace-app.js')
PRESENTER = Path('webapp/js/dz-buyer-product.js')


def require_once(text: str, needle: str, label: str) -> None:
    count = text.count(needle)
    if count != 1:
        raise SystemExit(f'{label}: expected 1 anchor, got {count}')


market = MARKETPLACE.read_text(encoding='utf-8')
presenter = PRESENTER.read_text(encoding='utf-8')

if 'const productColorMediaCache = new Map();' in market:
    raise SystemExit('Task 10 buyer helpers already exist; refusing duplicate patch')

open_anchor = 'function openProductDetail(product) {'
require_once(market, open_anchor, 'openProductDetail')
open_at = market.index(open_anchor)

block_start_marker = "    const oldImgEl = document.getElementById('productImg');\n"
block_end_marker = "    else {\n        productImgEl.innerHTML = `<div style=\"font-size:80px;\">🛍</div>`;\n    }\n"
start = market.index(block_start_marker, open_at)
end = market.index(block_end_marker, start) + len(block_end_marker)
media_block = market[start:end]

old_photos = """    const allPhotos = Array.isArray(product.photos) && product.photos.length > 0
        ? product.photos
        : (product.photo ? [product.photo] : []);
"""
old_order = """    const mediaSlides = [];
    if (product.video_url)
        mediaSlides.push({ type: 'video', url: product.video_url });
    allPhotos.forEach(p => mediaSlides.push({ type: 'photo', url: p }));
"""
old_photo_idx = "            const photoIdx = product.video_url ? i - 1 : i;"
for needle, label in [
    (old_photos, 'global photo source'),
    (old_order, 'media ordering'),
    (old_photo_idx, 'fullscreen photo index'),
]:
    require_once(media_block, needle, label)

media_block = media_block.replace(
    old_photos,
    """    const allPhotos = Array.isArray(photos)
        ? photos.map(value => String(value || '').trim()).filter(Boolean)
        : [];
    activeProductPhotos = [...allPhotos];
""",
)
media_block = media_block.replace(
    old_order,
    """    const mediaSlides = [];
    const photosFirst = Boolean(options.photosFirst);
    if (photosFirst)
        allPhotos.forEach(p => mediaSlides.push({ type: 'photo', url: p }));
    if (product.video_url)
        mediaSlides.push({ type: 'video', url: product.video_url });
    if (!photosFirst)
        allPhotos.forEach(p => mediaSlides.push({ type: 'photo', url: p }));
""",
)
media_block = media_block.replace(old_photo_idx, "            const photoIdx = allPhotos.indexOf(m.url);")

helpers = r'''const productColorMediaCache = new Map();
const productColorMediaInFlight = new Map();
let activeProductPhotos = [];

function getGeneralProductPhotos(product) {
    const photos = Array.isArray(product?.photos)
        ? product.photos.map(value => String(value || '').trim()).filter(Boolean)
        : [];
    if (photos.length)
        return [...new Set(photos)];
    const primary = String(product?.photo || '').trim();
    return primary ? [primary] : [];
}

function normalizeBuyerColorMedia(value) {
    if (!value || typeof value !== 'object' || Array.isArray(value))
        return {};
    const normalized = {};
    Object.entries(value).forEach(([rawColor, rawGallery]) => {
        const color = String(rawColor || '').trim();
        if (!color || !Array.isArray(rawGallery))
            return;
        const gallery = [...new Set(rawGallery
            .map(url => String(url || '').trim())
            .filter(Boolean))].slice(0, 5);
        if (gallery.length)
            normalized[color] = gallery;
    });
    return normalized;
}

function getProductColorPhotos(product, color) {
    const productId = String(product?.id || '').trim();
    const colorKey = String(color || '').trim().toLocaleLowerCase('ru-RU');
    if (!productId || !colorKey || !productColorMediaCache.has(productId))
        return [];
    const mapping = productColorMediaCache.get(productId) || {};
    const matchedKey = Object.keys(mapping).find(key => String(key || '').trim().toLocaleLowerCase('ru-RU') === colorKey);
    const gallery = matchedKey ? mapping[matchedKey] : null;
    return Array.isArray(gallery) ? [...gallery] : [];
}

function renderProductMedia(product, photos, options = {}) {
__DZ_MEDIA_BLOCK__
    window.dispatchEvent(new CustomEvent('dz:buyer-product-media-changed', {
        detail: {
            product,
            color: selectedColor || null,
            photos: [...activeProductPhotos],
            mapped: Boolean(options.photosFirst)
        }
    }));
}

async function ensureProductColorMedia(product) {
    const productId = String(product?.id || '').trim();
    if (!productId)
        return {};
    if (productColorMediaCache.has(productId))
        return productColorMediaCache.get(productId);
    if (productColorMediaInFlight.has(productId))
        return productColorMediaInFlight.get(productId);

    const request = apiJson(`/public/product-media?product_id=${encodeURIComponent(productId)}`)
        .then(({ data, ok }) => {
            const responseProductId = String(data?.product_id || '').trim();
            const mapping = ok && responseProductId === productId
                ? normalizeBuyerColorMedia(data?.color_media)
                : {};
            productColorMediaCache.set(productId, mapping);
            return mapping;
        })
        .catch(error => {
            console.warn('[product-color-media] lazy media unavailable:', error);
            const fallback = {};
            productColorMediaCache.set(productId, fallback);
            return fallback;
        })
        .finally(() => {
            productColorMediaInFlight.delete(productId);
        });
    productColorMediaInFlight.set(productId, request);
    return request;
}

function applySelectedProductMedia() {
    const product = currentProduct;
    if (!product)
        return;
    const productId = String(product.id || '').trim();
    if (!productColorMediaCache.has(productId))
        return;
    const colorPhotos = getProductColorPhotos(product, selectedColor);
    if (colorPhotos.length) {
        renderProductMedia(product, colorPhotos, { photosFirst: true });
        return;
    }
    renderProductMedia(product, getGeneralProductPhotos(product), { photosFirst: false });
}

'''.replace('__DZ_MEDIA_BLOCK__', media_block.rstrip())

market = market[:open_at] + helpers + market[open_at:]
# Recalculate the original block location after helper insertion and replace only inside openProductDetail.
open_at = market.index(open_anchor)
start = market.index(block_start_marker, open_at)
end = market.index(block_end_marker, start) + len(block_end_marker)
replacement = """    renderProductMedia(product, getGeneralProductPhotos(product), { photosFirst: false });
    const colorMediaProductId = String(product.id || '').trim();
    void ensureProductColorMedia(product).then(() => {
        if (!currentProduct || String(currentProduct.id || '').trim() !== colorMediaProductId)
            return;
        applySelectedProductMedia();
    });
"""
market = market[:start] + replacement + market[end:]

select_old = """function selectColor(btn, color) {
    if (btn.disabled)
        return;
    document.querySelectorAll('#productColors [data-variant-color]').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    selectedColor = color;
    const t = document.getElementById('colorsTitle');
    if (t)
        t.classList.remove('select-required');
    refreshProductVariantButtons();
}
"""
select_new = select_old.replace(
    "    refreshProductVariantButtons();\n}",
    "    refreshProductVariantButtons();\n    applySelectedProductMedia();\n}",
)
require_once(market, select_old, 'selectColor authority')
market = market.replace(select_old, select_new)

fullscreen_old = """    const allPhotos = Array.isArray(product.photos) && product.photos.length > 0
        ? product.photos
        : (product.photo ? [product.photo] : []);
"""
fullscreen_new = """    const allPhotos = activeProductPhotos.length
        ? [...activeProductPhotos]
        : getGeneralProductPhotos(product);
"""
# Only openFullscreen should still contain the old global-photo block now.
require_once(market, fullscreen_old, 'openFullscreen global photos')
market = market.replace(fullscreen_old, fullscreen_new)

bind_start = presenter.index('    function bindHeroMedia() {')
bind_end = presenter.index('\n    function ensureInfoIcon', bind_start)
old_bind = presenter[bind_start:bind_end]
new_bind = r'''    function bindHeroMedia() {
        const frame = document.getElementById('productImg');
        if (!frame) return;
        if (frame.dataset.dzHeroMediaBound !== 'true') {
            frame.dataset.dzHeroMediaBound = 'true';
            frame.addEventListener('click', event => {
                if (!event.target.closest('.photo-dot')) return;
                window.queueMicrotask(() => syncHeroAspect(frame));
            });
        }
        const slider = frame.querySelector('.photo-slider');
        if (slider && slider.dataset.dzHeroAspectBound !== 'true') {
            slider.dataset.dzHeroAspectBound = 'true';
            slider.addEventListener('transitionend', () => syncHeroAspect(frame));
        }
        frame.querySelectorAll('img, video').forEach(media => {
            if (media.dataset.dzHeroAspectBound === 'true') return;
            media.dataset.dzHeroAspectBound = 'true';
            const eventName = media.tagName === 'IMG' ? 'load' : 'loadedmetadata';
            media.addEventListener(eventName, () => syncHeroAspect(frame), { once: true });
        });
        syncHeroAspect(frame);
    }
'''
presenter = presenter[:bind_start] + new_bind + presenter[bind_end:]

opened_listener = """    window.addEventListener('dz:buyer-product-opened', event => {
        decorate(event.detail?.product || window._openProduct || null);
    });
"""
require_once(presenter, opened_listener, 'buyer product opened listener')
media_listener = opened_listener + """
    window.addEventListener('dz:buyer-product-media-changed', () => {
        bindHeroMedia();
    });
"""
presenter = presenter.replace(opened_listener, media_listener)

if presenter.count('MutationObserver') != 0:
    raise SystemExit('Presenter must not introduce MutationObserver')
if presenter.count('/public/product-media') != 0:
    raise SystemExit('Presenter must not own color-media API reads')
if market.count('new MutationObserver') != 1:
    raise SystemExit(f'Unexpected marketplace MutationObserver count: {market.count("new MutationObserver")}')
if market.count('/public/product-media') != 1:
    raise SystemExit(f'Unexpected product-media endpoint count: {market.count("/public/product-media")}')
if market.count("new CustomEvent('dz:buyer-product-media-changed'") != 1:
    raise SystemExit('Expected exactly one explicit buyer media-change dispatch')

MARKETPLACE.write_text(market, encoding='utf-8')
PRESENTER.write_text(presenter, encoding='utf-8')
print('TASK10_PATCH_OK')
