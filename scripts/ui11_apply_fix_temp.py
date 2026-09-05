from pathlib import Path
import re


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count}")
    return text.replace(old, new, 1)


index_path = Path("webapp/index.html")
index = index_path.read_text(encoding="utf-8")
old_shell = '<div class="nevo-ref-seller-logo" id="profileSellerLogo" aria-hidden="true">D</div>'
new_shell = (
    '<div class="nevo-ref-seller-logo" id="profileSellerLogo" aria-hidden="true">'
    '<svg data-dz-seller-store-fallback="1" viewBox="0 0 24 24" width="55%" height="55%" '
    'fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
    'stroke-linejoin="round" aria-hidden="true" focusable="false">'
    '<path d="M4 10v9h16v-9"/>'
    '<path d="M3 5h18l-1 5a3 3 0 0 1-5 1.6A3.6 3.6 0 0 1 12 13a3.6 3.6 0 0 1-3-1.4A3 3 0 0 1 4 10L3 5Z"/>'
    '<path d="M9 19v-4h6v4"/>'
    '</svg></div>'
)
index = replace_once(index, old_shell, new_shell, "seller shell fallback")
composition = '<script src="./js/frontend-composition.js?v=17.7.8"></script>'
owner_then_composition = '<script src="./js/dz-seller-identity.js?v=UI11.0"></script>\n' + composition
if "dz-seller-identity.js?v=UI11.0" in index:
    raise SystemExit("UI-11 owner script already present")
index = replace_once(index, composition, owner_then_composition, "owner script order")
index_path.write_text(index, encoding="utf-8")

marketplace_path = Path("webapp/js/marketplace-app.js")
marketplace = marketplace_path.read_text(encoding="utf-8")
marketplace_pattern = re.compile(
    r"function renderSellerProfileLogo\(seller\) \{.*?\n\}\nfunction renderSellerWorkspace\(seller\) \{",
    re.S,
)
marketplace_replacement = """function renderSellerProfileLogo(seller) {
    const target = document.getElementById('profileSellerLogo');
    if (!target)
        return;
    const identity = window.DZ_SELLER_IDENTITY;
    if (!identity || typeof identity.render !== 'function') {
        target.replaceChildren();
        return;
    }
    identity.render(target, seller);
}
function renderSellerWorkspace(seller) {"""
marketplace, count = marketplace_pattern.subn(marketplace_replacement, marketplace, count=1)
if count != 1:
    raise SystemExit(f"marketplace identity owner replacement count={count}")
marketplace_path.write_text(marketplace, encoding="utf-8")

profile_path = Path("webapp/js/seller-workspace-profile.js")
profile = profile_path.read_text(encoding="utf-8")
profile_pattern = re.compile(
    r"        const avatar = node\('div', 'swprofile-avatar'\);.*?        const copy = node\('div', 'swprofile-identity-copy'\);",
    re.S,
)
profile_replacement = """        const avatar = node('div', 'swprofile-avatar');
        const identity = window.DZ_SELLER_IDENTITY;
        if (identity && typeof identity.render === 'function') identity.render(avatar, sellerState);
        const copy = node('div', 'swprofile-identity-copy');"""
profile, count = profile_pattern.subn(profile_replacement, profile, count=1)
if count != 1:
    raise SystemExit(f"seller profile identity owner replacement count={count}")
profile_path.write_text(profile, encoding="utf-8")

telegram_path = Path("webapp/js/seller-workspace-telegram.js")
telegram = telegram_path.read_text(encoding="utf-8")
telegram_pattern = re.compile(
    r"        const avatar = el\('div', 'sn-seller-avatar'\);.*?        identity\.append\(avatar, el\('h1', '', clean\(value && value\.shop_name, 100\) \|\| 'Мой магазин'\)\);",
    re.S,
)
telegram_replacement = """        const avatar = el('div', 'sn-seller-avatar');
        const sellerIdentity = window.DZ_SELLER_IDENTITY;
        if (sellerIdentity && typeof sellerIdentity.render === 'function') sellerIdentity.render(avatar, value);
        identity.append(avatar, el('h1', '', clean(value && value.shop_name, 100) || 'Мой магазин'));"""
telegram, count = telegram_pattern.subn(telegram_replacement, telegram, count=1)
if count != 1:
    raise SystemExit(f"seller telegram identity owner replacement count={count}")
telegram_path.write_text(telegram, encoding="utf-8")
