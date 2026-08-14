from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def patch(path, old, new):
    target = ROOT / path
    value = target.read_text(encoding='utf-8')
    count = value.count(old)
    if count != 1:
        raise SystemExit(f'PATCH_GUARD {path}: expected 1, found {count}')
    target.write_text(value.replace(old, new, 1), encoding='utf-8')

patch(
    'webapp/js/stage16-5-buyer-size-fit.js',
    """    const FIT = Object.freeze({\n        small: ['Маломерит', 'Рекомендуем рассмотреть размер больше привычного.'],\n        true_to_size: ['Размер в размер', 'Соответствует размерной сетке.'],\n        large: ['Большемерит', 'Рекомендуем рассмотреть размер меньше привычного.']\n    });\n""",
    """    const FIT = Object.freeze({\n        small: ['Маломерит', 'Рекомендуем рассмотреть размер больше привычного.'],\n        true_to_size: ['Размер в размер', 'Соответствует размерной сетке.'],\n        large: ['Большемерит', 'Рекомендуем рассмотреть размер меньше привычного.']\n    });\n    const FIT_SCALES = Object.freeze({\n        clothes_intl: Object.freeze(['XXS','XS','S','M','L','XL','XXL','3XL']),\n        clothes_ru: Object.freeze(['38','40','42','44','46','48','50','52','54','56','58','60']),\n        shoes_eu: Object.freeze(Array.from({ length: 23 }, (_, index) => String(index + 24)))\n    });\n""",
)
patch(
    'webapp/js/stage16-5-buyer-size-fit.js',
    """    function fitRecommendationRows(product, data) {\n        const config = fit(product);\n        if (!config || !recommendationScheme(data)) return [];\n        const offset = config.value === 'small' ? 1 : config.value === 'large' ? -1 : 0;\n        return data.rows.map((row, index) => {\n            const target = data.rows[index + offset];\n            if (!target) return null;\n            return { usual: clean(row.size, 50), recommended: clean(target.size, 50) };\n        }).filter(row => row && row.usual && row.recommended);\n    }\n""",
    """    function fitRecommendationRows(product, data) {\n        const config = fit(product);\n        const scheme = recommendationScheme(data);\n        const scale = FIT_SCALES[scheme];\n        if (!config || !scale) return [];\n        const usualOffset = config.value === 'small' ? -1 : config.value === 'large' ? 1 : 0;\n        const scaleIndex = new Map(scale.map((value, index) => [value.toLocaleLowerCase('ru-RU'), index]));\n        return data.rows.map(row => {\n            const recommended = clean(row.size, 50);\n            const index = scaleIndex.get(recommended.toLocaleLowerCase('ru-RU'));\n            if (index == null) return null;\n            const usual = scale[index + usualOffset];\n            return usual ? { usual, recommended } : null;\n        }).filter(Boolean);\n    }\n""",
)

reg = ROOT / 'scripts/stage16_5_5_ai_buyer_variant_regression_check.py'
value = reg.read_text(encoding='utf-8')
old = "need('fitRecommendationRows' in buyer and \"config.value === 'small' ? 1\" in buyer and \"config.value === 'large' ? -1\" in buyer, 'fit shift mapping')"
new = "need('FIT_SCALES' in buyer and 'fitRecommendationRows' in buyer and \"config.value === 'small' ? -1\" in buyer and \"config.value === 'large' ? 1\" in buyer, 'fit mapping against full standard scales')"
if value.count(old) != 1:
    raise SystemExit('PATCH_GUARD regression mapping assertion')
reg.write_text(value.replace(old, new, 1), encoding='utf-8')

report = ROOT / 'STAGE16_5_5_REPORT.md'
value = report.read_text(encoding='utf-8')
old = '- Buyer size guide gains known-scheme fit mapping: usual size → recommended size for this model.\n'
new = '- Buyer size guide gains known-scheme fit mapping against the full standard scale: usual size → actually available size for this model.\n'
if value.count(old) != 1:
    raise SystemExit('PATCH_GUARD report mapping line')
report.write_text(value.replace(old, new, 1), encoding='utf-8')

print('STAGE16_5_5_FULL_SCALE_MAPPING_OK')
