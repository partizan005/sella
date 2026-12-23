from __future__ import annotations

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
WEBAPP = REPO_ROOT / "webapp"
DEMO_DIR = WEBAPP / "preview-demo"
VERCEL_JSON = WEBAPP / "vercel.json"
PREVIEW_HOST_RE = re.compile(r"sella-.*-partizan005s-projects\.vercel\.app")


def _config() -> dict:
    return json.loads(VERCEL_JSON.read_text(encoding="utf-8"))


def test_preview_config_is_in_webapp_root_directory() -> None:
    assert VERCEL_JSON.is_file()


def test_rewrites_cover_public_demo_routes_and_are_preview_scoped() -> None:
    routes = {rule["source"]: rule for rule in _config()["rewrites"]}
    for source, destination in {
        "/public/home": "/preview-demo/home.json",
        "/public/categories": "/preview-demo/categories.json",
        "/public/catalog": "/preview-demo/catalog.json",
        "/public-catalog": "/preview-demo/catalog.json",
    }.items():
        rule = routes[source]
        assert rule["destination"] == destination
        has = rule["has"]
        assert has and all(entry["type"] == "host" for entry in has)
        pattern = re.compile(has[0]["value"])
        assert pattern.search("sella-git-stage-dz-visual-preview-partizan005s-projects.vercel.app")
        assert pattern.search("sella-r72kfxr6e-partizan005s-projects.vercel.app")
        assert not pattern.search("sella-chi.vercel.app")
        assert not pattern.search("p1.mlaiworld.com")


def test_rewrite_destinations_exist_and_stay_inside_preview_demo() -> None:
    for rule in _config()["rewrites"]:
        assert rule["destination"].startswith("/preview-demo/")
        assert (WEBAPP / rule["destination"].lstrip("/")).is_file()


def test_payment_and_order_writes_are_not_mapped_in_preview() -> None:
    sources = {rule["source"] for rule in _config()["rewrites"]}
    for forbidden in ("/send-order", "/orders", "/payments", "/favorites/add", "/reviews/submit", "/auth"):
        assert forbidden not in sources


def test_static_demo_payloads_match_demo_data_and_have_six_products() -> None:
    home = json.loads((DEMO_DIR / "home.json").read_text(encoding="utf-8"))
    catalog = json.loads((DEMO_DIR / "catalog.json").read_text(encoding="utf-8"))
    categories = json.loads((DEMO_DIR / "categories.json").read_text(encoding="utf-8"))
    assert home["ok"] is True
    assert len(home["products"]) == 6
    assert len(catalog["products"]) == 6
    assert catalog["total"] == 6
    assert categories["categories"]
    assert categories["fallback"] is False


def test_static_demo_payloads_reference_only_bundled_assets() -> None:
    text = "\n".join(path.read_text(encoding="utf-8") for path in sorted(DEMO_DIR.glob("*.json")))
    assert "http://" not in text
    assert "https://" not in text
    for asset in set(re.findall(r"/assets/[A-Za-z0-9_./-]+", text)):
        assert (WEBAPP / asset.lstrip("/")).is_file(), asset


def test_preview_headers_block_production_origins_only_on_preview_hosts() -> None:
    headers = _config()["headers"]
    assert headers
    for rule in headers:
        assert rule["has"][0]["type"] == "host"
        pattern = re.compile(rule["has"][0]["value"])
        assert pattern.search("sella-git-stage-dz-visual-preview-partizan005s-projects.vercel.app")
        assert not pattern.search("sella-chi.vercel.app")
    values = {item["key"]: item["value"] for item in headers[0]["headers"]}
    csp = values["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "img-src 'self' data: blob:" in csp
    assert "connect-src 'self'" in csp
    assert "supabase" not in csp
    assert "nevo-api" not in csp
    assert values["Referrer-Policy"] == "no-referrer"
    assert "no-store" in values["Cache-Control"]


def test_runtime_strips_share_token_and_forces_same_origin() -> None:
    runtime = (WEBAPP / "js" / "visual-preview-runtime.js").read_text(encoding="utf-8")
    assert "_vercel_share" in runtime
    assert "history.replaceState" in runtime
    assert "VISUAL_PREVIEW_SAME_ORIGIN_ONLY" in runtime
    assert "sella-chi.vercel.app" not in runtime
    index = (WEBAPP / "index.html").read_text(encoding="utf-8")
    assert index.index("visual-preview-runtime.js") < index.index("nevo-critical-runtime-fallback")
