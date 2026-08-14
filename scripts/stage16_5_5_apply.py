from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding='utf-8')


def write(path: str, value: str) -> None:
    target = ROOT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(value, encoding='utf-8')


def replace_once(path: str, old: str, new: str) -> None:
    value = read(path)
    count = value.count(old)
    if count != 1:
        raise SystemExit(f'PATCH_GUARD {path}: expected 1 match, found {count}')
    write(path, value.replace(old, new, 1))


# 1. Gemini REST auth: current Google API contract uses x-goog-api-key header.
replace_once(
    'bot/api.py',
    'API_VERSION = "3C.20.3"',
    'API_VERSION = "3C.20.4"',
)
replace_once(
    'bot/api.py',
    '''        api_key = os.getenv("GEMINI_API_KEY")\n        if not api_key:\n            return web.json_response({"ok": False, "error": "AI not configured"}, status=500)''',
    '''        api_key = os.getenv("GEMINI_API_KEY")\n        if not api_key:\n            print("[generate_description] GEMINI_API_KEY is missing", flush=True)\n            return web.json_response(\n                {"ok": False, "error": "AI не настроен на сервере", "code": "AI_NOT_CONFIGURED"},\n                status=500,\n            )''',
)
replace_once(
    'bot/api.py',
    '''        gemini_model = (os.getenv("GEMINI_MODEL", "gemini-3.6-flash").strip() or "gemini-3.6-flash")[:80]\n        gemini_query = urllib.parse.urlencode({"key": api_key})\n        gemini_url = (\n            "https://generativelanguage.googleapis.com/v1beta/models/"\n            f"{gemini_model}:generateContent?{gemini_query}"\n        )''',
    '''        gemini_model = (os.getenv("GEMINI_MODEL", "gemini-3.6-flash").strip() or "gemini-3.6-flash")[:80]\n        gemini_url = (\n            "https://generativelanguage.googleapis.com/v1beta/models/"\n            f"{gemini_model}:generateContent"\n        )''',
)
replace_once(
    'bot/api.py',
    '''                    headers={"Accept": "application/json", "Accept-Encoding": "identity"},''',
    '''                    headers={\n                        "Accept": "application/json",\n                        "Accept-Encoding": "identity",\n                        "x-goog-api-key": api_key,\n                    },''',
)

# 2. Seller AI: migrate only trusted legacy Supabase product covers through current media upload.
old_upload = '''    async function ensurePhotoUploaded(item) {\n        if (item.url) return item.url;\n        if (!item.file) throw new Error('Фото недоступно');\n        const blob = await prepareProductImage(item.file);\n        item.url = await uploadMedia(blob, 'product_image', 'product-' + Date.now() + '.jpg');\n        item.uploadedThisSession = true;\n        return item.url;\n    }\n'''
new_upload = old_upload + '''\n    function productStorageUrlKind(value) {\n        const raw = safeImage(value);\n        if (!raw) return '';\n        try {\n            const url = new URL(raw);\n            const configured = String((window.NEVO_CONFIG && window.NEVO_CONFIG.SUPABASE_URL) || window.SUPABASE_URL || '');\n            if (!configured || url.origin !== new URL(configured).origin) return '';\n            const prefix = '/storage/v1/object/public/products/';\n            if (!url.pathname.startsWith(prefix)) return '';\n            const relative = decodeURIComponent(url.pathname.slice(prefix.length));\n            const ownerPrefix = `sellers/${sellerId()}/product-images/`;\n            if (relative.startsWith(ownerPrefix)) return 'owned';\n            return relative && !relative.startsWith('sellers/') ? 'legacy' : '';\n        } catch (_) {\n            return '';\n        }\n    }\n\n    async function ensureAiCover(item) {\n        if (!item) throw new Error('Фото недоступно');\n        if (!item.url) return ensurePhotoUploaded(item);\n        const kind = productStorageUrlKind(item.url);\n        if (kind === 'owned') return item.url;\n        if (kind !== 'legacy') {\n            throw new Error('Замените первое фото: AI работает только с обложкой, загруженной через DZ.');\n        }\n\n        editorTone('Подготавливаем старую обложку для AI…', '');\n        const response = await fetch(item.url, {\n            method: 'GET',\n            credentials: 'omit',\n            cache: 'no-store',\n            headers: { 'Accept': 'image/*' }\n        });\n        if (!response.ok) throw new Error('Не удалось подготовить старую обложку. Загрузите фото заново.');\n        const maxSourceBytes = 12 * 1024 * 1024;\n        const declaredSize = Number(response.headers.get('Content-Length') || 0);\n        if (declaredSize > maxSourceBytes) throw new Error('Старое фото слишком большое. Загрузите его заново.');\n        const source = await response.blob();\n        if (!String(source.type || '').startsWith('image/') || !source.size || source.size > maxSourceBytes) {\n            throw new Error('Старое фото не удалось безопасно обработать. Загрузите его заново.');\n        }\n        const prepared = await prepareProductImage(source);\n        const previousUrl = item.url;\n        item.url = await uploadMedia(prepared, 'product_image', 'product-ai-' + Date.now() + '.jpg');\n        item.uploadedThisSession = true;\n        item.legacyAiSource = previousUrl;\n        renderMedia();\n        return item.url;\n    }\n'''
replace_once('webapp/js/seller-workspace-products.js', old_upload, new_upload)
replace_once(
    'webapp/js/seller-workspace-products.js',
    '            const cover = await ensurePhotoUploaded(editorState.photos[0]);',
    '            const cover = await ensureAiCover(editorState.photos[0]);',
)

# 3. One and only one add-product plus owner: the DOM text glyph.
replace_once(
    'webapp/css/stage16-2g-telegram-ui.css',
    '''/* True optical centre: no text glyph baseline dependency. */\n#sellerWorkspacePage .seller-workspace-primary-action {\n  width: 38px !important;\n  min-width: 38px !important;\n  height: 38px !important;\n  min-height: 38px !important;\n  padding: 0 !important;\n  border: 0 !important;\n  border-radius: 50% !important;\n  background:\n    linear-gradient(#fff,#fff) center / 16px 2px no-repeat,\n    linear-gradient(#fff,#fff) center / 2px 16px no-repeat,\n    var(--g-blue) !important;\n  color: transparent !important;\n  font-size: 0 !important;\n  line-height: 0 !important;\n  box-shadow: none !important;\n  transform: none !important;\n}\n''',
    '''/* Single glyph owner: the literal + in the button DOM. */\n#sellerWorkspacePage .seller-workspace-primary-action {\n  width: 38px !important;\n  min-width: 38px !important;\n  height: 38px !important;\n  min-height: 38px !important;\n  display: grid !important;\n  place-items: center !important;\n  padding: 0 0 2px !important;\n  border: 0 !important;\n  border-radius: 50% !important;\n  background: var(--g-blue) !important;\n  background-image: none !important;\n  color: #fff !important;\n  font-size: 31px !important;\n  font-weight: 300 !important;\n  line-height: 1 !important;\n  box-shadow: none !important;\n  transform: none !important;\n}\n#sellerWorkspacePage .seller-workspace-primary-action::before,\n#sellerWorkspacePage .seller-workspace-primary-action::after { content: none !important; display: none !important; }\n''',
)
replace_once(
    'webapp/css/stage16-5-4-category-sizing.css',
    '''/* Stage 16.5.4 — category-aware sizing + Telegram-native destructive confirmation. */\n#sellerWorkspacePage .seller-workspace-primary-action {\n    position: relative !important;\n    background: var(--sn-accent, var(--g-blue, var(--nv-accent, #0a84ff))) !important;\n    background-image: none !important;\n    color: transparent !important;\n    font-size: 0 !important;\n    line-height: 0 !important;\n}\n#sellerWorkspacePage .seller-workspace-primary-action::before,\n#sellerWorkspacePage .seller-workspace-primary-action::after {\n    content: '' !important;\n    position: absolute !important;\n    left: 50% !important;\n    top: 50% !important;\n    width: 18px !important;\n    height: 2px !important;\n    border-radius: 999px !important;\n    background: #fff !important;\n    transform: translate(-50%, -50%) !important;\n    pointer-events: none !important;\n}\n#sellerWorkspacePage .seller-workspace-primary-action::after { transform: translate(-50%, -50%) rotate(90deg) !important; }\n''',
    '''/* Stage 16.5.4 — category-aware sizing + Telegram-native destructive confirmation. */\n/* Compatibility guard: the literal DOM + is the sole glyph owner. */\n#sellerWorkspacePage .seller-workspace-primary-action {\n    background: var(--sn-accent, var(--g-blue, var(--nv-accent, #0a84ff))) !important;\n    background-image: none !important;\n    color: #fff !important;\n    font-size: 31px !important;\n    font-weight: 300 !important;\n    line-height: 1 !important;\n}\n#sellerWorkspacePage .seller-workspace-primary-action::before,\n#sellerWorkspacePage .seller-workspace-primary-action::after { content: none !important; display: none !important; }\n''',
)

# 4. Fit-aware size mapping in the buyer guide.
replace_once(
    'webapp/js/stage16-5-buyer-size-fit.js',
    "    const BUILD = '16.5.4';",
    "    const BUILD = '16.5.5';",
)
replace_once(
    'webapp/js/stage16-5-buyer-size-fit.js',
    "        return rows.length ? { type: category, source: clean(source.source, 30) || 'seller', rows } : null;",
    "        return rows.length ? { type: category, source: clean(source.source, 30) || 'seller', scheme: clean(extras(product).size_scheme, 40), rows } : null;",
)
anchor = '''    function renderFit(product) {\n'''
insert = '''    function recommendationScheme(data) {\n        const known = new Set(['clothes_intl', 'clothes_ru', 'shoes_eu']);\n        if (!data || data.source !== 'dz_standard') return '';\n        if (known.has(data.scheme)) return data.scheme;\n        const values = data.rows.map(row => clean(row.size, 50));\n        if (data.type === 'shoes' && values.every(value => /^\\d{2}$/.test(value))) return 'shoes_eu';\n        if (data.type === 'clothes') {\n            const intl = new Set(['XXS','XS','S','M','L','XL','XXL','3XL']);\n            if (values.every(value => intl.has(value.toUpperCase()))) return 'clothes_intl';\n            if (values.every(value => /^\\d{2}$/.test(value) && Number(value) >= 38 && Number(value) <= 60 && Number(value) % 2 === 0)) return 'clothes_ru';\n        }\n        return '';\n    }\n\n    function fitRecommendationRows(product, data) {\n        const config = fit(product);\n        if (!config || !recommendationScheme(data)) return [];\n        const offset = config.value === 'small' ? 1 : config.value === 'large' ? -1 : 0;\n        return data.rows.map((row, index) => {\n            const target = data.rows[index + offset];\n            if (!target) return null;\n            return { usual: clean(row.size, 50), recommended: clean(target.size, 50) };\n        }).filter(row => row && row.usual && row.recommended);\n    }\n\n    function fitRecommendationHost(body) {\n        let host = document.getElementById('dzSizeFitRecommendations');\n        if (host) return host;\n        const table = body?.closest?.('table');\n        if (!table || !table.parentNode) return null;\n        host = el('section', 'dz-size-fit-recommendations');\n        host.id = 'dzSizeFitRecommendations';\n        table.parentNode.insertBefore(host, table);\n        return host;\n    }\n\n    function renderFitRecommendations(product, data, body) {\n        const host = fitRecommendationHost(body);\n        if (!host) return;\n        const rows = fitRecommendationRows(product, data);\n        host.replaceChildren();\n        if (!rows.length) { host.hidden = true; return; }\n        host.hidden = false;\n        host.append(el('strong', 'dz-size-fit-recommendations-title', 'Подбор по посадке'),\n            el('small', 'dz-size-fit-recommendations-help', 'Ваш обычный размер → размер этой модели'));\n        const list = el('div', 'dz-size-fit-map');\n        rows.forEach(item => {\n            const chip = el('div', 'dz-size-fit-map-item');\n            chip.dataset.usualSize = item.usual;\n            chip.dataset.recommendedSize = item.recommended;\n            chip.append(el('span', '', item.usual), el('b', '', '→'), el('strong', '', item.recommended));\n            list.appendChild(chip);\n        });\n        host.appendChild(list);\n    }\n\n'''
value = read('webapp/js/stage16-5-buyer-size-fit.js')
if value.count(anchor) != 1:
    raise SystemExit(f'PATCH_GUARD buyer insert: expected 1 anchor, found {value.count(anchor)}')
write('webapp/js/stage16-5-buyer-size-fit.js', value.replace(anchor, insert + anchor, 1))
replace_once(
    'webapp/js/stage16-5-buyer-size-fit.js',
    '''        document.querySelectorAll('#sizeGuideModalRows tr[data-size-guide-size]').forEach(row =>\n            row.classList.toggle('is-selected', Boolean(key) && row.dataset.sizeGuideSize.toLocaleLowerCase('ru-RU') === key));\n''',
    '''        document.querySelectorAll('#sizeGuideModalRows tr[data-size-guide-size]').forEach(row =>\n            row.classList.toggle('is-selected', Boolean(key) && row.dataset.sizeGuideSize.toLocaleLowerCase('ru-RU') === key));\n        document.querySelectorAll('#dzSizeFitRecommendations [data-recommended-size]').forEach(item =>\n            item.classList.toggle('is-selected', Boolean(key) && clean(item.dataset.recommendedSize, 50).toLocaleLowerCase('ru-RU') === key));\n''',
)
replace_once(
    'webapp/js/stage16-5-buyer-size-fit.js',
    '''        const data = chart(product);\n        head.replaceChildren(); body.replaceChildren();\n        if (!data) { link.style.display = 'none'; return; }\n        const config = fit(product);\n''',
    '''        const data = chart(product);\n        head.replaceChildren(); body.replaceChildren();\n        if (!data) {\n            link.style.display = 'none';\n            const recommendations = document.getElementById('dzSizeFitRecommendations');\n            if (recommendations) recommendations.hidden = true;\n            return;\n        }\n        const config = fit(product);\n        renderFitRecommendations(product, data, body);\n''',
)

# 5. Cache-bust Stage 16.5 modules and load dedicated buyer option CSS.
replace_once(
    'webapp/js/runtime-stability.js',
    "    const DZ_STAGE16_5_BUILD = '16.5.4';",
    "    const DZ_STAGE16_5_BUILD = '16.5.5';",
)
style_anchor = '''        if (!document.querySelector('link[data-dz-stage16-5-4-style]')) {\n            const sizingStyle = document.createElement('link');\n            sizingStyle.rel = 'stylesheet';\n            sizingStyle.href = './css/stage16-5-4-category-sizing.css?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD);\n            sizingStyle.dataset.dzStage16_5_4Style = DZ_STAGE16_5_BUILD;\n            document.head.appendChild(sizingStyle);\n        }\n'''
style_new = style_anchor + '''        if (!document.querySelector('link[data-dz-stage16-5-5-style]')) {\n            const buyerVariantStyle = document.createElement('link');\n            buyerVariantStyle.rel = 'stylesheet';\n            buyerVariantStyle.href = './css/stage16-5-5-buyer-variant-ux.css?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD);\n            buyerVariantStyle.dataset.dzStage16_5_5Style = DZ_STAGE16_5_BUILD;\n            document.head.appendChild(buyerVariantStyle);\n        }\n'''
replace_once('webapp/js/runtime-stability.js', style_anchor, style_new)

# 6. Buyer touch targets, stronger color visibility, fit mapping presentation.
write('webapp/css/stage16-5-5-buyer-variant-ux.css', '''/* Stage 16.5.5 — buyer variant visibility + fit recommendations. */\nbody.nevo-native-app .nv-product-options #productSizes,\nbody.nevo-native-app .nv-product-options #productColors {\n    gap: 8px !important;\n    margin: 9px 0 14px !important;\n}\nbody.nevo-native-app .nv-product-options #sizesTitle,\nbody.nevo-native-app .nv-product-options #colorsTitle {\n    font-size: 16px !important;\n    font-weight: 650 !important;\n    line-height: 1.25 !important;\n}\nbody.nevo-native-app .nv-product-options .size-btn {\n    min-width: 50px !important;\n    min-height: 46px !important;\n    padding: 0 14px !important;\n    border-radius: 12px !important;\n    font-size: 15px !important;\n    font-weight: 600 !important;\n    line-height: 1 !important;\n}\nbody.nevo-native-app .nv-product-options #productColors .size-btn {\n    min-width: 0 !important;\n    min-height: 48px !important;\n    gap: 9px !important;\n    padding: 0 14px 0 11px !important;\n}\nbody.nevo-native-app .nv-product-options #productColors .size-btn > span:first-child {\n    width: 20px !important;\n    height: 20px !important;\n    border-width: 2px !important;\n    box-shadow: 0 0 0 1px rgba(118,118,128,.28) !important;\n}\nbody.nevo-native-app .nv-product-options .size-btn.active {\n    box-shadow: inset 0 0 0 1px rgba(255,255,255,.16) !important;\n}\nbody.nevo-native-app .nv-product-options .size-btn.sold-out {\n    opacity: .42 !important;\n}\n.dz-size-fit-recommendations {\n    margin: 10px 0 14px;\n    padding: 12px;\n    border-radius: 14px;\n    background: var(--surface2, rgba(118,118,128,.10));\n}\n.dz-size-fit-recommendations[hidden] { display: none !important; }\n.dz-size-fit-recommendations-title,\n.dz-size-fit-recommendations-help { display: block; }\n.dz-size-fit-recommendations-title {\n    color: var(--text, #111);\n    font-size: 15px;\n    font-weight: 650;\n}\n.dz-size-fit-recommendations-help {\n    margin-top: 3px;\n    color: var(--text-secondary, #8e8e93);\n    font-size: 12px;\n    line-height: 1.3;\n}\n.dz-size-fit-map {\n    display: flex;\n    gap: 7px;\n    margin-top: 10px;\n    padding-bottom: 1px;\n    overflow-x: auto;\n    overscroll-behavior-x: contain;\n    scrollbar-width: none;\n}\n.dz-size-fit-map::-webkit-scrollbar { display: none; }\n.dz-size-fit-map-item {\n    min-height: 36px;\n    flex: 0 0 auto;\n    display: inline-flex;\n    align-items: center;\n    gap: 6px;\n    padding: 0 10px;\n    border-radius: 10px;\n    color: var(--text-secondary, #8e8e93);\n    background: var(--surface, #fff);\n    font-size: 14px;\n}\n.dz-size-fit-map-item b { color: var(--text-secondary, #8e8e93); font-weight: 500; }\n.dz-size-fit-map-item strong { color: var(--accent, #0a84ff); font-weight: 700; }\n.dz-size-fit-map-item.is-selected {\n    box-shadow: inset 0 0 0 1.5px var(--accent, #0a84ff);\n}\n''')

# 7. Evolve existing regression pins without rewriting already-closed behavior.
replace_once(
    'scripts/stage16_5_inventory_size_fit_regression_check.js',
    '''requireTrue(runtime.includes("const DZ_STAGE16_5_BUILD = '16.5.4'"), 'shared runtime must pin the Stage 16.5.4 cache-busted loader build');''',
    '''requireTrue(runtime.includes("const DZ_STAGE16_5_BUILD = '16.5.5'"), 'shared runtime must pin the Stage 16.5.5 cache-busted loader build');''',
)
replace_once(
    'scripts/stage16_5_2_editor_ai_regression_check.py',
    '''require("const DZ_STAGE16_5_BUILD = '16.5.4'" in runtime, "runtime cache build is not 16.5.4")''',
    '''require("const DZ_STAGE16_5_BUILD = '16.5.5'" in runtime, "runtime cache build is not 16.5.5")''',
)
replace_once(
    'scripts/stage16_5_4_category_sizing_regression_check.py',
    '''need("const BUILD = '16.5.4'" in buyer, 'buyer build')''',
    '''need("const BUILD = '16.5.5'" in buyer, 'buyer build')''',
)
replace_once(
    'scripts/stage16_5_4_category_sizing_regression_check.py',
    '''need("DZ_STAGE16_5_BUILD = '16.5.4'" in runtime and 'stage16-5-4-category-sizing.css' in runtime, 'cache/preload')''',
    '''need("DZ_STAGE16_5_BUILD = '16.5.5'" in runtime and 'stage16-5-4-category-sizing.css' in runtime, 'cache/preload')''',
)
replace_once(
    'scripts/stage16_5_4_category_sizing_regression_check.py',
    '''need('background-image: none !important' in css and '.seller-workspace-primary-action::before' in css, 'single plus owner')''',
    '''need('background-image: none !important' in css and 'content: none !important' in css, 'single plus compatibility guard')''',
)

write('scripts/stage16_5_5_ai_buyer_variant_regression_check.py', '''from pathlib import Path\n\nROOT = Path(__file__).resolve().parents[1]\n\ndef text(path): return (ROOT / path).read_text(encoding='utf-8')\ndef need(value, message):\n    if not value: raise SystemExit('STAGE16_5_5_REGRESSION: ' + message)\n\napi = text('bot/api.py')\nproducts = text('webapp/js/seller-workspace-products.js')\nbuyer = text('webapp/js/stage16-5-buyer-size-fit.js')\nruntime = text('webapp/js/runtime-stability.js')\ng2 = text('webapp/css/stage16-2g-telegram-ui.css')\ng4 = text('webapp/css/stage16-5-4-category-sizing.css')\nux = text('webapp/css/stage16-5-5-buyer-variant-ux.css')\n\nneed('API_VERSION = "3C.20.4"' in api, 'API version')\nneed('"x-goog-api-key": api_key' in api, 'Gemini header auth')\nneed('urlencode({"key": api_key})' not in api, 'Gemini key remains in URL')\nneed('AI_NOT_CONFIGURED' in api, 'missing AI configuration code')\nneed('ensureAiCover' in products and 'productStorageUrlKind' in products, 'legacy cover migration')\nneed("kind === 'owned'" in products and "kind !== 'legacy'" in products, 'legacy cover trust boundary')\nneed("uploadMedia(prepared, 'product_image'" in products, 'legacy cover trusted upload')\nneed('12 * 1024 * 1024' in products, 'legacy source bound')\nneed("const cover = await ensureAiCover(editorState.photos[0]);" in products, 'AI uses migrated cover')\nneed('linear-gradient(#fff,#fff) center / 16px 2px no-repeat' not in g2, 'old plus gradient owner')\nneed("color: #fff !important" in g2 and 'font-size: 31px !important' in g2, 'DOM plus glyph')\nneed("content: '' !important" not in g4, 'pseudo plus owner remains')\nneed('content: none !important' in g4, 'pseudo plus disabled')\nneed("const BUILD = '16.5.5'" in buyer, 'buyer build')\nneed('fitRecommendationRows' in buyer and "config.value === 'small' ? 1" in buyer and "config.value === 'large' ? -1" in buyer, 'fit shift mapping')\nneed("['clothes_intl', 'clothes_ru', 'shoes_eu']" in buyer, 'known fit schemes')\nneed("data.source !== 'dz_standard'" in buyer, 'custom guides are not guessed')\nneed('Ваш обычный размер → размер этой модели' in buyer, 'fit recommendation explanation')\nneed("DZ_STAGE16_5_BUILD = '16.5.5'" in runtime and 'stage16-5-5-buyer-variant-ux.css' in runtime, '16.5.5 runtime cache/style')\nneed('min-height: 46px !important' in ux and 'font-size: 15px !important' in ux, 'buyer size visibility')\nneed('min-height: 48px !important' in ux and 'width: 20px !important' in ux, 'buyer color visibility')\nneed('.dz-size-fit-map-item.is-selected' in ux, 'fit map selected state')\nfor source in (products, buyer):\n    need('service_role' not in source, 'privileged frontend credential')\n    need('new MutationObserver' not in source, 'MutationObserver patching')\nprint('STAGE16_5_5_AI_BUYER_VARIANT_REGRESSION_OK')\n''')

write('STAGE16_5_5_REPORT.md', '''# Stage 16.5.5 — AI + Buyer Variant UX Repair\n\n## Changed\n- Safe migration of legacy Supabase product covers through the current trusted media pipeline before AI generation.\n- Gemini REST authentication moved to the documented `x-goog-api-key` header; model remains `gemini-3.6-flash`.\n- Seller add-product action has one glyph owner only.\n- Buyer size guide gains known-scheme fit mapping: usual size → recommended size for this model.\n- Buyer size/color touch targets and color swatches are larger and more legible.\n\n## Security / architecture\n- No SQL/schema changes.\n- Existing strict server media ownership/integrity validation remains intact.\n- Legacy cover migration accepts only the configured Supabase public products bucket and re-uploads via trusted `/media/upload`.\n- Custom/seller size charts are never shifted automatically; recommendations are limited to known DZ standard schemes.\n- No payment or Control Plane changes.\n\n## Verification\n- Python/JavaScript syntax.\n- Existing Stage 16.5 regression suite.\n- Dedicated Stage 16.5.5 AI/buyer/plus regression.\n''')

print('STAGE16_5_5_PATCH_APPLIED')
