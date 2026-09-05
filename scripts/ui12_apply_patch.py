from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return (ROOT / path).read_text(encoding='utf-8')


def write(path, text):
    (ROOT / path).write_text(text, encoding='utf-8')


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise SystemExit(f'{label}: expected exactly 1 match, found {count}')
    return text.replace(old, new, 1)


def replace_wrapper(path, typed=True, indent='    '):
    text = read(path)
    arg = 'type' if typed else ''
    pattern = re.compile(
        rf'^{re.escape(indent)}function haptic\({arg}\) \{{.*?^{re.escape(indent)}\}}\n',
        re.MULTILINE | re.DOTALL,
    )
    matches = list(pattern.finditer(text))
    if len(matches) != 1:
        raise SystemExit(f'{path}: expected one haptic wrapper, found {len(matches)}')
    if typed:
        replacement = (
            f'{indent}function haptic(type) {{\n'
            f"{indent}    if (type === 'success' || type === 'error' || type === 'warning') {{\n"
            f"{indent}        if (typeof window.hapticNotification === 'function') window.hapticNotification(type);\n"
            f'{indent}        return;\n'
            f'{indent}    }}\n'
            f"{indent}    if (type === 'impact') {{\n"
            f"{indent}        if (typeof window.hapticImpact === 'function') window.hapticImpact('light');\n"
            f'{indent}        return;\n'
            f'{indent}    }}\n'
            f"{indent}    if (typeof window.hapticSelection === 'function') window.hapticSelection();\n"
            f'{indent}}}\n'
        )
    else:
        replacement = (
            f'{indent}function haptic() {{\n'
            f"{indent}    if (typeof window.hapticSelection === 'function') window.hapticSelection();\n"
            f'{indent}}}\n'
        )
    text = pattern.sub(replacement, text, count=1)
    write(path, text)


def remove_haptic_from_function(path, name):
    text = read(path)
    start_match = re.search(rf'(?m)^\s*(?:async\s+)?function\s+{re.escape(name)}\s*\(', text)
    if not start_match:
        raise SystemExit(f'{path}:{name}: function not found')
    next_match = re.search(r'(?m)^\s*(?:async\s+)?function\s+[A-Za-z0-9_$]+\s*\(', text[start_match.end():])
    end = start_match.end() + next_match.start() if next_match else len(text)
    segment = text[start_match.start():end]
    if segment.count('haptic();') != 1:
        raise SystemExit(f'{path}:{name}: expected one default haptic call, found {segment.count("haptic();")}')
    segment = segment.replace('haptic();', '', 1)
    text = text[:start_match.start()] + segment + text[end:]
    write(path, text)


# Buyer semantics: selection only on a real value change.
path = 'webapp/js/marketplace-app.js'
text = read(path)
text = replace_once(
    text,
    """function selectSize(btn, size) {\n    if (btn.disabled)\n        return;\n    document.querySelectorAll('#productSizes [data-variant-size]').forEach(b => b.classList.remove('active'));\n    btn.classList.add('active');\n    selectedSize = size;\n    const t = document.getElementById('sizesTitle');\n    if (t)\n        t.classList.remove('select-required');\n    refreshProductVariantButtons();\n}\n""",
    """function selectSize(btn, size) {\n    if (btn.disabled)\n        return;\n    const changed = selectedSize !== size;\n    document.querySelectorAll('#productSizes [data-variant-size]').forEach(b => b.classList.remove('active'));\n    btn.classList.add('active');\n    selectedSize = size;\n    const t = document.getElementById('sizesTitle');\n    if (t)\n        t.classList.remove('select-required');\n    refreshProductVariantButtons();\n    if (changed && typeof window.hapticSelection === 'function')\n        window.hapticSelection();\n}\n""",
    'buyer size selection',
)
text = replace_once(
    text,
    """function selectColor(btn, color) {\n    if (btn.disabled)\n        return;\n    document.querySelectorAll('#productColors [data-variant-color]').forEach(b => b.classList.remove('active'));\n    btn.classList.add('active');\n    selectedColor = color;\n    const t = document.getElementById('colorsTitle');\n    if (t)\n        t.classList.remove('select-required');\n    refreshProductVariantButtons();\n    applySelectedProductMedia();\n}\n""",
    """function selectColor(btn, color) {\n    if (btn.disabled)\n        return;\n    const changed = selectedColor !== color;\n    document.querySelectorAll('#productColors [data-variant-color]').forEach(b => b.classList.remove('active'));\n    btn.classList.add('active');\n    selectedColor = color;\n    const t = document.getElementById('colorsTitle');\n    if (t)\n        t.classList.remove('select-required');\n    refreshProductVariantButtons();\n    applySelectedProductMedia();\n    if (changed && typeof window.hapticSelection === 'function')\n        window.hapticSelection();\n}\n""",
    'buyer color selection',
)
text = replace_once(
    text,
    """    saveCart();\n    if (!options.silent)\n        showCartToast();\n}\nfunction syncContextCartBar()""",
    """    saveCart();\n    if (!options.silent && typeof window.hapticImpact === 'function')\n        window.hapticImpact('light');\n    if (!options.silent)\n        showCartToast();\n}\nfunction syncContextCartBar()""",
    'buyer add-to-cart impact',
)
write(path, text)

# Seller modules delegate to telegram-auth.js instead of owning Telegram HapticFeedback.
for seller_path in [
    'webapp/js/seller-workspace-profile.js',
    'webapp/js/seller-workspace-telegram.js',
    'webapp/js/seller-workspace-products.js',
    'webapp/js/dz-early-launch-tariffs.js',
]:
    replace_wrapper(seller_path, typed=True, indent='    ' if 'tariffs' not in seller_path else '  ')

for seller_path in [
    'webapp/js/seller-workspace-polish.js',
    'webapp/js/stage16-2h-seller-ux.js',
]:
    replace_wrapper(seller_path, typed=False, indent='  ')

# Stage 16.2G has both selection changes and a deliberate share action.
replace_wrapper('webapp/js/stage16-2g-telegram-ui.js', typed=True, indent='  ')
text = read('webapp/js/stage16-2g-telegram-ui.js')
text = replace_once(
    text,
    """    app.openTelegramLink(telegramShareUrl(telegramMiniAppUrl(slug), title));\n    haptic();\n""",
    """    app.openTelegramLink(telegramShareUrl(telegramMiniAppUrl(slug), title));\n    haptic('impact');\n""",
    'seller share impact',
)
write('webapp/js/stage16-2g-telegram-ui.js', text)

# Remove feedback whose only meaning was opening/closing/navigation.
text = read('webapp/js/seller-workspace-profile.js')
text = replace_once(text, """            openCanonicalTariffs();\n            haptic();\n""", """            openCanonicalTariffs();\n""", 'profile tariff open noise')
write('webapp/js/seller-workspace-profile.js', text)

remove_haptic_from_function('webapp/js/seller-workspace-telegram.js', 'openStatusSheet')
remove_haptic_from_function('webapp/js/seller-workspace-telegram.js', 'openView')

for function_name in [
    'openPhotoGuide',
    'openCropEditor',
    'showDiscardOverlay',
    'requestColorMediaPruneConfirmation',
    'requestDeleteConfirmation',
    'openEditor',
]:
    remove_haptic_from_function('webapp/js/seller-workspace-products.js', function_name)

text = read('webapp/js/dz-early-launch-tariffs.js')
text = replace_once(text, """      haptic('success');\n      openSellerBot();\n""", """      haptic('impact');\n      openSellerBot();\n""", 'seller bot action impact')
text = replace_once(text, """      renderCheckout(section);\n      haptic();\n""", """      renderCheckout(section);\n""", 'checkout close noise')
text = replace_once(text, """    haptic('success');\n  }\n\n  function buildTariffs()""", """    haptic('impact');\n  }\n\n  function buildTariffs()""", 'checkout open impact')
write('webapp/js/dz-early-launch-tariffs.js', text)
remove_haptic_from_function('webapp/js/dz-early-launch-tariffs.js', 'closeTariffSheet')
remove_haptic_from_function('webapp/js/dz-early-launch-tariffs.js', 'openTariffSheet')

# Hard safety contract: no seller module may own Telegram HapticFeedback directly.
for seller_path in [
    'webapp/js/seller-workspace-profile.js',
    'webapp/js/seller-workspace-telegram.js',
    'webapp/js/seller-workspace-products.js',
    'webapp/js/seller-workspace-polish.js',
    'webapp/js/stage16-2g-telegram-ui.js',
    'webapp/js/stage16-2h-seller-ux.js',
    'webapp/js/dz-early-launch-tariffs.js',
]:
    text = read(seller_path)
    if 'HapticFeedback' in text:
        raise SystemExit(f'{seller_path}: direct HapticFeedback ownership remains')
    if not any(name in text for name in ('hapticSelection', 'hapticNotification', 'hapticImpact')):
        raise SystemExit(f'{seller_path}: centralized haptic helper missing')

print('UI-12 production patch applied successfully')
