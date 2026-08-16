from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "webapp" / "index.html"
REF_CSS = ROOT / "webapp" / "css" / "nevo-reference-final.css"
SELLER = ROOT / "webapp" / "js" / "seller-workspace-telegram.js"


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"STAGE_17_5B_PATCH_FAIL: {label}: expected 1 match, found {count}")
    return text.replace(old, new, 1)


def patch_index() -> None:
    text = INDEX.read_text(encoding="utf-8")
    start = text.find('<section class="nevo-ref-profile-identity"')
    end = text.find('</section>', start)
    if start < 0 or end < 0:
        raise SystemExit("STAGE_17_5B_PATCH_FAIL: buyer identity section not found")
    end += len('</section>')
    block = text[start:end]
    arrow = '            <span class="nevo-ref-chevron" aria-hidden="true">›</span>\n'
    if block.count(arrow) != 1:
        raise SystemExit(f"STAGE_17_5B_PATCH_FAIL: buyer identity chevron expected 1, found {block.count(arrow)}")
    block = block.replace(arrow, '', 1)
    INDEX.write_text(text[:start] + block + text[end:], encoding="utf-8")


def patch_css() -> None:
    text = REF_CSS.read_text(encoding="utf-8")
    text = replace_once(
        text,
        '.nevo-ref-profile-identity{display:grid;grid-template-columns:60px minmax(0,1fr) 18px;',
        '.nevo-ref-profile-identity{display:grid;grid-template-columns:60px minmax(0,1fr);',
        'buyer identity grid',
    )
    REF_CSS.write_text(text, encoding="utf-8")


def patch_seller() -> None:
    text = SELLER.read_text(encoding="utf-8")
    anchor = """    function telegramShopUrl(value) {\n"""
    status_fn = """    function sellerStatusLabel(value) {\n        const status = clean(value, 40).toLowerCase();\n        const labels = {\n            active: 'Активен',\n            pending: 'На модерации',\n            inactive: 'Неактивен',\n            blocked: 'Приостановлен',\n            suspended: 'Приостановлен'\n        };\n        return labels[status] || clean(value, 40) || 'Активен';\n    }\n\n"""
    text = replace_once(text, anchor, status_fn + anchor, 'seller status presenter')
    text = replace_once(
        text,
        "        } else avatar.textContent = (clean(value && value.shop_name, 1) || 'N').toUpperCase();",
        "        } else avatar.textContent = (clean(value && value.shop_name, 1) || 'D').toUpperCase();",
        'seller avatar fallback',
    )
    text = replace_once(
        text,
        "        identity.appendChild(el('p', '', `${planLabel(value && value.plan)} · ${clean(value && value.status, 40) || 'active'}`));",
        "        identity.appendChild(el('p', '', `${planLabel(value && value.plan)} · ${sellerStatusLabel(value && value.status)}`));",
        'seller identity status',
    )
    SELLER.write_text(text, encoding="utf-8")


def main() -> None:
    patch_index()
    patch_css()
    patch_seller()
    print("STAGE_17_5B_PATCH_OK")


if __name__ == "__main__":
    main()
