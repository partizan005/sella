from pathlib import Path


def replace_once(path, old, new):
    target = Path(path)
    text = target.read_text(encoding="utf-8")
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{path}: expected exactly one match, found {count}: {old[:80]!r}")
    target.write_text(text.replace(old, new), encoding="utf-8")


replace_once("webapp/js/dz-home-v2.js", "const BUILD = 'UI18B.0';", "const BUILD = 'UI18B.2';")
replace_once(
    "webapp/js/dz-home-v2.js",
    "categories: deriveCategoryModel(products, activeAudience),\n            primary: primaryProducts(products, activeAudience, 8),",
    "categories: deriveCategoryModel(products, activeAudience).slice(0, 4),\n            primary: primaryProducts(products, activeAudience, 3),",
)
replace_once(
    "webapp/js/dz-home-v2.js",
    "function openCategory(key) {\n        if (typeof root.openCategory === 'function') root.openCategory(key);\n    }",
    "function openCategory(key) {\n        if (typeof root.navigateToCategory === 'function') {\n            root.navigateToCategory(key, { subcategory: '', presetKey: '', presetLabel: '' });\n            return;\n        }\n        if (typeof root.openCategory === 'function') root.openCategory(key);\n    }",
)

css = Path("webapp/css/dz-home-v2.css")
text = css.read_text(encoding="utf-8")
changes = [
    (
        "body.nevo-native-app .dz-home-audience {\n    min-height: 48px;\n    display: grid;\n    grid-template-columns: repeat(4, minmax(0, 1fr));",
        "body.nevo-native-app .dz-home-audience {\n    min-height: 48px;\n    display: grid;\n    grid-template-columns: repeat(3, minmax(0, 1fr));",
    ),
    (
        "body.nevo-native-app .dz-home-audience-option {\n    min-width: 0;\n    min-height: 40px;\n    padding: 0 6px;\n    border: 0;\n    border-radius: 18px;\n    color: var(--dz-home-muted);\n    background: transparent;\n    font: inherit;\n    font-size: 11.5px;\n    font-weight: 700;",
        "body.nevo-native-app .dz-home-audience-option {\n    min-width: 0;\n    min-height: 40px;\n    padding: 0 6px;\n    border: 0;\n    border-radius: 18px;\n    color: var(--dz-home-muted);\n    background: transparent;\n    font: inherit;\n    font-size: 11.5px;\n    font-weight: 650;",
    ),
    (
        "body.nevo-native-app .dz-home-hero h1 {\n    max-width: 290px;\n    margin: 0;\n    color: #fff;\n    font-family: var(--nv-font);\n    font-size: clamp(23px, 6.4vw, 31px);\n    font-weight: 900;",
        "body.nevo-native-app .dz-home-hero h1 {\n    max-width: 290px;\n    margin: 0;\n    color: #fff;\n    font-family: var(--nv-font);\n    font-size: clamp(23px, 6.4vw, 31px);\n    font-weight: 800;",
    ),
    (
        "body.nevo-native-app .dz-home-section-head h2 {\n    margin: 0;\n    color: var(--dz-home-text);\n    font-family: var(--nv-font);\n    font-size: 18px;\n    font-weight: 900;\n    line-height: 1.12;\n    letter-spacing: -.035em;",
        "body.nevo-native-app .dz-home-section-head h2 {\n    margin: 0;\n    color: var(--dz-home-text);\n    font-family: var(--nv-font);\n    font-size: 18px;\n    font-weight: 700;\n    line-height: 1.16;\n    letter-spacing: -.02em;",
    ),
    (
        "body.nevo-native-app .dz-home-section-more {\n    flex: none;\n    min-height: 30px;\n    display: inline-flex;\n    align-items: center;\n    color: var(--dz-home-blue);\n    font-size: 10px;\n    font-weight: 800;",
        "body.nevo-native-app .dz-home-section-more {\n    flex: none;\n    min-height: 30px;\n    display: inline-flex;\n    align-items: center;\n    color: var(--dz-home-blue);\n    font-size: 10px;\n    font-weight: 650;",
    ),
    (
        "body.nevo-native-app .dz-home-category-card strong {\n    display: block;\n    margin-top: 6px;\n    overflow: hidden;\n    font-size: 10px;\n    font-weight: 780;",
        "body.nevo-native-app .dz-home-category-card strong {\n    display: block;\n    margin-top: 6px;\n    overflow: hidden;\n    font-size: 10px;\n    font-weight: 650;",
    ),
    (
        "body.nevo-native-app .dz-home-product-name {\n    display: block;\n    min-height: 26px;\n    margin-top: 7px;\n    overflow: hidden;\n    font-size: 10.5px;\n    font-weight: 740;",
        "body.nevo-native-app .dz-home-product-name {\n    display: block;\n    min-height: 26px;\n    margin-top: 7px;\n    overflow: hidden;\n    font-size: 10.5px;\n    font-weight: 650;",
    ),
    (
        "body.nevo-native-app .dz-home-product-price {\n    font-size: 13px;\n    font-weight: 900;",
        "body.nevo-native-app .dz-home-product-price {\n    font-size: 13px;\n    font-weight: 800;",
    ),
    (
        "body.nevo-native-app .dz-home-promo-copy strong {\n    margin-top: 2px;\n    font-size: 17px;\n    font-weight: 900;",
        "body.nevo-native-app .dz-home-promo-copy strong {\n    margin-top: 2px;\n    font-size: 17px;\n    font-weight: 800;",
    ),
    (
        "body.nevo-native-app .dz-home-store-copy strong {\n    overflow: hidden;\n    font-size: 11px;\n    font-weight: 820;",
        "body.nevo-native-app .dz-home-store-copy strong {\n    overflow: hidden;\n    font-size: 11px;\n    font-weight: 650;",
    ),
    (
        "body.nevo-native-app .dz-home-seller-cta strong {\n    font-size: 12px;\n    font-weight: 850;",
        "body.nevo-native-app .dz-home-seller-cta strong {\n    font-size: 12px;\n    font-weight: 650;",
    ),
]
for old, new in changes:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"webapp/css/dz-home-v2.css: expected one match, found {count}: {old[:70]!r}")
    text = text.replace(old, new)

marker = "/* ===== PRODUCT RAIL ===== */"
if text.count(marker) != 1:
    raise SystemExit("product rail marker mismatch")
layout = """/* UI18B UAT: the Home is a glanceable storefront, not an endless carousel. */
body.nevo-native-app .dz-home-category-rail {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 10px;
    overflow: visible;
    padding: 0 var(--dz-home-inline) 3px;
    scroll-snap-type: none;
}

body.nevo-native-app .dz-home-category-card {
    width: 100%;
    flex: none;
}

body.nevo-native-app .dz-home-primary .dz-home-product-rail {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
    overflow: visible;
    padding: 0 var(--dz-home-inline) 3px;
    scroll-snap-type: none;
}

body.nevo-native-app .dz-home-primary .dz-home-product-card {
    width: 100%;
    flex: none;
}

"""
text = text.replace(marker, layout + marker)
css.write_text(text, encoding="utf-8")

replace_once("webapp/js/frontend-composition.js", "const BUILD = '17.7.24';", "const BUILD = '17.7.25';")
replace_once("webapp/js/frontend-composition.js", "const DZ_HOME_V2_BUILD = 'UI18B.0';", "const DZ_HOME_V2_BUILD = 'UI18B.2';")
replace_once("webapp/js/frontend-composition.js", "const DZ_CATALOG_HUB_V2_BUILD = 'UI18B.0';", "const DZ_CATALOG_HUB_V2_BUILD = 'UI18B.2';")
replace_once("webapp/index.html", "./js/frontend-composition.js?v=17.7.24", "./js/frontend-composition.js?v=17.7.25")
