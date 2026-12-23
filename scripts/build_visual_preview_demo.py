"""Build static demo API JSON for the Vercel visual preview.

Reads visual_preview_demo_data.py and writes webapp/preview-demo/*.json.
webapp/vercel.json rewrites the preview-only /public/* routes to these files
on Vercel Preview deployments. The files are committed, so the Vercel preview
serves the demo API without any server-side code.

Usage:
    python3 scripts/build_visual_preview_demo.py
    python3 scripts/build_visual_preview_demo.py --check
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import visual_preview_demo_data as demo  # noqa: E402

OUT_DIR = REPO_ROOT / "webapp" / "preview-demo"


def build_payloads() -> dict[str, object]:
    return {
        "home.json": demo.home_payload(),
        "categories.json": {"categories": demo.category_registry_rows(), "fallback": False},
        "catalog.json": demo.catalog_payload(None),
        "product-media.json": demo.PRODUCT_MEDIA,
        "my-orders.json": demo.order_history_payload(),
        "favorites.json": demo.FAVORITES,
        "seller-products.json": demo.SELLER_PRODUCTS,
        "seller-orders.json": demo.SELLER_ORDERS,
        "seller-returns-list.json": {"items": [], "total": 0},
        "seller-product-variants.json": {"items": []},
        "seller-analytics.json": demo.SELLER_ANALYTICS,
        "seller-taxonomy.json": demo.seller_taxonomy_payload(),
        "seller-profile.json": demo.SELLER_PROFILE,
        "subscription-status.json": demo.SUBSCRIPTION_STATUS,
        "notification-preferences.json": {"email": True, "push": True},
        "heartbeat.json": {"ok": True},
        "track-event.json": {"ok": True},
        "reviews-public.json": {"ok": True, "summaries": {}, "seller_summary": None, "reviews": []},
    }


def serialize(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build static demo JSON for the Vercel visual preview")
    parser.add_argument("--check", action="store_true", help="verify committed files match the demo data")
    args = parser.parse_args()

    payloads = build_payloads()
    expected = {name: serialize(payload) for name, payload in payloads.items()}
    if args.check:
        stale = []
        for name, text in sorted(expected.items()):
            target = OUT_DIR / name
            if not target.is_file() or target.read_text(encoding="utf-8") != text:
                stale.append(name)
        extra = sorted(
            path.name for path in OUT_DIR.glob("*.json") if path.name not in expected
        ) if OUT_DIR.is_dir() else []
        for name in stale:
            print(f"stale: webapp/preview-demo/{name}", file=sys.stderr)
        for name in extra:
            print(f"unexpected: webapp/preview-demo/{name}", file=sys.stderr)
        return 1 if stale or extra else 0

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, text in sorted(expected.items()):
        (OUT_DIR / name).write_text(text, encoding="utf-8")
    print(f"wrote {len(expected)} files to webapp/preview-demo")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
