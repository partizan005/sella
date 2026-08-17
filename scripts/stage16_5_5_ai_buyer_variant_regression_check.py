from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def text(path): return (ROOT / path).read_text(encoding='utf-8')
def need(value, message):
    if not value: raise SystemExit('STAGE16_5_5_REGRESSION: ' + message)

api = text('bot/api.py')
products = text('webapp/js/seller-workspace-products.js')
buyer = text('webapp/js/stage16-5-buyer-size-fit.js')
composition = text('webapp/js/frontend-composition.js')
g2 = text('webapp/css/stage16-2g-telegram-ui.css')
g4 = text('webapp/css/stage16-5-4-category-sizing.css')
ux = text('webapp/css/stage16-5-5-buyer-variant-ux.css')

need('API_VERSION = "3C.20.8"' in api, 'API version')
need('"x-goog-api-key": api_key' in api, 'Gemini header auth')
need('urlencode({"key": api_key})' not in api, 'Gemini key remains in URL')
need('AI_NOT_CONFIGURED' in api, 'missing AI configuration code')
need('ensureAiCover' in products and 'productStorageUrlKind' in products, 'legacy cover migration')
need("kind === 'owned'" in products and "kind !== 'legacy'" in products, 'legacy cover trust boundary')
need("uploadMedia(prepared, 'product_image'" in products, 'legacy cover trusted upload')
need('12 * 1024 * 1024' in products, 'legacy source bound')
need("const cover = await ensureAiCover(editorState.photos[0]);" in products, 'AI uses migrated cover')
need('linear-gradient(#fff,#fff) center / 16px 2px no-repeat' not in g2, 'old plus gradient owner')
need("color: #fff !important" in g2 and 'font-size: 31px !important' in g2, 'DOM plus glyph')
need("content: '' !important" not in g4, 'pseudo plus owner remains')
need('content: none !important' in g4, 'pseudo plus disabled')
need("const BUILD = '16.5.5'" in buyer, 'buyer build')
need('FIT_SCALES' in buyer and 'fitRecommendationRows' in buyer and "config.value === 'small' ? -1" in buyer and "config.value === 'large' ? 1" in buyer, 'fit mapping against full standard scales')
need("['clothes_intl', 'clothes_ru', 'shoes_eu']" in buyer, 'known fit schemes')
need("data.source !== 'dz_standard'" in buyer, 'custom guides are not guessed')
need('Ваш обычный размер → размер этой модели' in buyer, 'fit recommendation explanation')
need("DZ_STAGE16_5_BUILD = '16.5.5'" in composition and 'stage16-5-5-buyer-variant-ux.css' in composition, '16.5.5 composition cache/style')
need('min-height: 46px !important' in ux and 'font-size: 15px !important' in ux, 'buyer size visibility')
need('min-height: 48px !important' in ux and 'width: 20px !important' in ux, 'buyer color visibility')
need('.dz-size-fit-map-item.is-selected' in ux, 'fit map selected state')
for source in (products, buyer):
    need('service_role' not in source, 'privileged frontend credential')
    need('new MutationObserver' not in source, 'MutationObserver patching')
print('STAGE16_5_5_AI_BUYER_VARIANT_REGRESSION_OK')
