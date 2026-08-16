from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INDEX_PATH = ROOT / "webapp" / "index.html"
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "nevo-regression.yml"


def replace_exact_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"STAGE_17_5A_PATCH_FAIL: {label}: expected 1 match, found {count}")
    return text.replace(old, new, 1)


def remove_tag_containing(text: str, tag: str, marker: str, label: str) -> str:
    marker_count = text.count(marker)
    if marker_count != 1:
        raise SystemExit(f"STAGE_17_5A_PATCH_FAIL: {label}: expected 1 marker, found {marker_count}")
    marker_at = text.find(marker)
    start = text.rfind(f"<{tag}", 0, marker_at + 1)
    if start < 0:
        raise SystemExit(f"STAGE_17_5A_PATCH_FAIL: {label}: opening <{tag}> not found")
    closing = f"</{tag}>"
    end = text.find(closing, marker_at)
    if end < 0:
        raise SystemExit(f"STAGE_17_5A_PATCH_FAIL: {label}: closing {closing} not found")
    end += len(closing)

    # Consume only indentation/newline immediately around the removed element.
    line_start = text.rfind("\n", 0, start) + 1
    if text[line_start:start].strip() == "":
        start = line_start
    while end < len(text) and text[end] in " \t":
        end += 1
    if end < len(text) and text[end] == "\n":
        end += 1
    return text[:start] + text[end:]


def patch_index() -> None:
    text = INDEX_PATH.read_text(encoding="utf-8")

    text = remove_tag_containing(
        text,
        "section",
        'class="nevo-ref-card nevo-ref-balance-card"',
        "unbacked balance card",
    )

    for label in ("Недавно просмотренные", "Адреса доставки", "Способы оплаты"):
        marker = f"onclick=\"openReferencePlaceholder('{label}')\""
        text = remove_tag_containing(text, "button", marker, f"placeholder row {label}")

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
