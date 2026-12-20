from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def text(path): return (ROOT / path).read_text(encoding='utf-8')
def need(value, message):
    if not value: raise SystemExit('STAGE16_5_5_REGRESSION: ' + message)

api = text('bot/api.py')
products = text('webapp/js/seller-workspace-products.js')
buyer = text('webapp/js/dz-buyer-size-fit.js')
product_css = text('webapp/css/dz-buyer-product.css')
buyer_css = text('webapp/css/dz-buyer-size-fit.css')
composition = text('webapp/js/frontend-composition.js') + '\n' + text('webapp/js/frontend-core-composition.js')
g2 = text('webapp/css/stage16-2g-telegram-ui.css')
g4 = text('webapp/css/stage16-5-4-category-sizing.css')

need('API_VERSION = "3C.20.8"' in api, 'API version')
need('"x-goog-api-key": api_key' in api, 'Gemini header auth')
need('urlencode({"key": api_key})' not in api, 'Gemini key remains in URL')
need('AI_NOT_CONFIGURED' in api, 'missing AI configuration code')
need('ensureAiCover' in products and 'productStorageUrlKind' in products, 'legacy cover migration')
need("kind === 'owned'" in products and "kind !== 'legacy'" in products, 'legacy cover trust boundary')
need("uploadMedia(prepared, 'product_image'" in products, 'legacy cover trusted upload')
need('12 * 1024 * 1024' in products, 'legacy source bound')
need('const coverItem = coverPhotoItem(currentEditorColors());' in products and 'const cover = await ensureAiCover(coverItem);' in products, 'AI uses selected global cover')
need('linear-gradient(#fff,#fff) center / 16px 2px no-repeat' not in g2, 'old plus gradient owner')
need("color: #fff !important" in g2 and 'font-size: 31px !important' in g2, 'DOM plus glyph')
need("content: '' !important" not in g4, 'pseudo plus owner remains')
need('content: none !important' in g4, 'pseudo plus disabled')

need("const BUILD = '1.1.0'" in buyer, 'canonical buyer size-fit build')
need('FIT_SCALES' in buyer and 'fitRecommendationRows' in buyer and "config.value === 'small' ? -1" in buyer and "config.value === 'large' ? 1" in buyer, 'fit mapping against full standard scales')
need("['clothes_intl', 'clothes_ru', 'shoes_eu']" in buyer, 'known fit schemes')
need("data.source !== 'dz_standard'" in buyer, 'custom guides are not guessed')
need('Ваш обычный размер → размер этой модели' in buyer, 'fit recommendation explanation')

need("DZ_BUYER_PRODUCT_BUILD = 'PILOT3.1.6B.9'" in composition, 'canonical PDP build pin')
need("DZ_BUYER_SIZE_FIT_BUILD = 'SUPERADMIN2B.0'" in composition, 'canonical size-fit build pin')
need('dz-buyer-product.css' in composition and 'dz-buyer-product.js' in composition, 'canonical buyer PDP owner must be composed')
need('dz-buyer-size-fit.css' in composition and 'dz-buyer-size-fit.js' in composition, 'canonical buyer size-fit owner must be composed')
need('stage16-5-5-buyer-variant-ux.css' not in composition, 'retired buyer variant override must not return')
need('stage16-5-buyer-size-fit.js' not in composition, 'retired mixed buyer runtime must not return')

need('height:42px' in product_css and 'min-height:42px' in product_css and 'font-size:14px' in product_css, 'buyer size control must use compact canonical PDP geometry')
need('width:40px' in product_css and 'height:40px' in product_css, 'buyer color control must use compact canonical PDP geometry')
need('background:var(--dz-telegram-blue)' in product_css and 'box-shadow:0 0 0 2px var(--dz-telegram-blue)' in product_css, 'buyer PDP active controls must use canonical DZ blue')
need('.dz-size-fit-map-item.is-selected' in buyer_css, 'fit map selected state')

for source in (products, buyer):
    need('service_role' not in source, 'privileged frontend credential')
    need('new MutationObserver' not in source, 'MutationObserver patching')
print('STAGE16_5_5_AI_BUYER_VARIANT_REGRESSION_OK')
