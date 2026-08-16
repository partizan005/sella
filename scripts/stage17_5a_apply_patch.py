from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INDEX_PATH = ROOT / "webapp" / "index.html"
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "nevo-regression.yml"


def replace_exact_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"STAGE_17_5A_PATCH_FAIL: {label}: expected 1 match, found {count}")
    return text.replace(old, new, 1)


def regex_remove_once(text: str, pattern: str, label: str) -> str:
    updated, count = re.subn(pattern, "", text, count=1, flags=re.S)
    if count != 1:
        raise SystemExit(f"STAGE_17_5A_PATCH_FAIL: {label}: expected 1 match, found {count}")
    return updated


def patch_index() -> None:
    text = INDEX_PATH.read_text(encoding="utf-8")

    text = regex_remove_once(
        text,
        r'\n\s*<section class="nevo-ref-card nevo-ref-balance-card" aria-label="Баланс DZ">.*?</section>\s*',
        "unbacked balance card",
    )

    for label in ("Недавно просмотренные", "Адреса доставки", "Способы оплаты"):
        pattern = (
            r'\n\s*<button class="nevo-ref-list-row" type="button" '
            r'onclick="openReferencePlaceholder\(\'' + re.escape(label) + r'\'\)">.*?</button>\s*'
        )
        text = regex_remove_once(text, pattern, f"placeholder row {label}")

    INDEX_PATH.write_text(text, encoding="utf-8")


def patch_workflow() -> None:
    text = WORKFLOW_PATH.read_text(encoding="utf-8")
    text = replace_exact_once(
        text,
        "            scripts/stage17_3_permanent_security_gate_regression_check.py\n",
        "            scripts/stage17_3_permanent_security_gate_regression_check.py \\\n            scripts/stage17_5a_buyer_profile_ux_regression_check.py\n",
        "Python syntax regression list",
    )
    text = replace_exact_once(
        text,
        "      - name: Payment readiness regression\n        run: python scripts/payment_readiness_regression_check.py\n",
        "      - name: Stage 17.5A buyer profile UX correctness regression\n        run: python scripts/stage17_5a_buyer_profile_ux_regression_check.py\n\n      - name: Payment readiness regression\n        run: python scripts/payment_readiness_regression_check.py\n",
        "Stage 17.5A workflow step",
    )
    WORKFLOW_PATH.write_text(text, encoding="utf-8")


def main() -> None:
    patch_index()
    patch_workflow()
    print("STAGE_17_5A_PATCH_OK")


if __name__ == "__main__":
    main()
