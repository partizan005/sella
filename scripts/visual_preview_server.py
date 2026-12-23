"""Local visual preview server for the DZ Telegram Mini App.

Serves webapp/ and demo API payloads from one origin so the Mini App can be
checked visually on iPhone (through a cloudflared tunnel) or desktop without
the production backend. Stdlib only.

Safety rules:
- Never contacts Supabase, nevo-api or any external host: all API paths are
  answered locally and a strict CSP blocks outside connect/image origins.
- The Telegram stub (scripts/visual_preview_assets/telegram_stub.js content)
  is served for the telegram-web-app.js URL ONLY when the request does not
  come from a real Telegram client (User-Agent check). Real Telegram clients
  get a redirect to the official telegram.org script so production behaviour
  is unchanged.
- Demo data uses reserved test ids (seller id 900001, user id 900001).

Usage:
    python3 scripts/visual_preview_server.py [--host 127.0.0.1] [--port 8081]

Then open http://127.0.0.1:8081/webapp/index.html (see docs/visual-preview.md).
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import posixpath
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent
WEBAPP_ROOT = REPO_ROOT / "webapp"
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import visual_preview_demo_data as demo  # noqa: E402

OFFICIAL_TELEGRAM_SCRIPT_URL = "https://telegram.org/js/telegram-web-app.js"
STUB_TELEGRAM_SCRIPT = """\
/* LOCAL VISUAL-PREVIEW TELEGRAM STUB — demo data only, never in production. */
(function () {
    'use strict';
    var initData = 'user=%7B%22id%22%3A900001%2C%22first_name%22%3A%22Preview%22%2C'
        + '%22last_name%22%3A%22User%22%2C%22username%22%3A%22preview_user%22%2C'
        + '%22allows_write_to_pm%22%3Atrue%7D&auth_date=1767000000&hash=0000preview0000'
        + '&start_param=preview';
    var haptic = { impactOccurred: function () {}, notificationOccurred: function () {}, selectionChanged: function () {} };
    var noop = function () {};
    var back = {
        onClicked: { on: noop, off: noop },
        onClick: noop, offClick: noop,
        show: noop, hide: noop, isVisible: false
    };
    window.Telegram = {
        WebApp: {
            initData: initData,
            initDataUnsafe: { user: { id: 900001, first_name: 'Preview', last_name: 'User', username: 'preview_user' } },
            version: '7.10', platform: 'web', colorScheme: 'light',
            themeParams: { bg_color: '#ffffff', text_color: '#0f172a', hint_color: '#64748b', link_color: '#2563eb', button_color: '#2563eb' },
            isExpanded: true, viewportHeight: window.innerHeight, viewportStableHeight: window.innerHeight,
            HapticFeedback: haptic, BackButton: back,
            onEvent: function () {}, offEvent: function () {},
            isVersionAtLeast: function () { return true; },
            openLink: function (url) { window.open(url, '_blank'); },
            openTelegramLink: function (url) { window.open(url, '_blank'); },
            ready: function () {}, expand: function () {}, close: function () {},
            enableClosingConfirmation: function () {}, disableVerticalSwipes: function () {},
            setHeaderColor: function () {}, setBackgroundColor: function () {}
        }
    };
    window.__DZ_VISUAL_PREVIEW__ = true;
})();
"""

# Overrides for the shared config so every request stays on this origin.
CONFIG_OVERRIDE_REPLACEMENTS = (
    (b"'https://nevo-api.twc1.net'", b"window.location.origin"),
    (b"'https://afuqlhopqxuxiyrmckwo.supabase.co'", b"window.location.origin"),
    (b"'sb_publishable_l0eJswsN_g_DJb5vWelysw_EA55hkpd'", b"''"),
)

# index.html loads the Telegram widget from the CDN; rewrite it in memory to
# the local handler (real Telegram clients are redirected to the official URL).
TELEGRAM_SRC_REPLACEMENTS = (
    (b'src="https://telegram.org/js/telegram-web-app.js"',
     b'src="/telegram-web-app.js"'),
)

# Demo placeholder images baked into index.html (production Supabase CDN).
CATEGORY_IMAGE_MAP = {
    "clothes": "clothes.jpg", "shoes": "shoes.jpg", "beauti": "beauty.jpg",
    "beauty": "beauty.jpg", "acces": "accessories.jpg", "parfem": "perfume.jpg",
    "perfume": "perfume.jpg",
}

CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://telegram.org; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "font-src 'self' data:; "
    "connect-src 'self'; "
    "media-src 'self' blob:; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)

# Preview-served copies of the URL sanitizers accept same-origin relative media
# paths, because the demo payloads live under /webapp/assets on this local
# server. Production files on disk are never modified.
SCRIPT_SHIMS = {
    "js/security.js": (
        b"const url = new URL(String(value), window.location.origin);\n"
        b"            return url.protocol === 'https:' ? url.href : '';",
        b"const raw = String(value).trim();\n"
        b"            if (raw.charAt(0) === '/' && raw.charAt(1) !== '/') return window.location.origin + raw;\n"
        b"            const url = new URL(raw, window.location.origin);\n"
        b"            const sameOriginHttp = window.location.protocol === 'http:' && url.origin === window.location.origin;\n"
        b"            return url.protocol === 'https:' || sameOriginHttp ? url.href : '';",
    ),
    "js/dz-taxonomy-registry.js": (
        b"const url = new URL(String(value || ''), 'https://dz.invalid/');\n"
        b"            return url.protocol === 'https:' ? url.href : '';",
        b"const raw = String(value || '').trim();\n"
        b"            if (raw.charAt(0) === '/' && raw.charAt(1) !== '/') return window.location.origin + raw;\n"
        b"            const url = new URL(raw, 'https://dz.invalid/');\n"
        b"            const sameOriginHttp = window.location.protocol === 'http:' && url.origin === window.location.origin;\n"
        b"            return url.protocol === 'https:' || sameOriginHttp ? url.href : '';",
    ),
}


def apply_script_shim(rel: str, body: bytes) -> bytes:
    shim = SCRIPT_SHIMS.get(rel)
    if shim is None:
        return body
    old, new = shim
    if old not in body:
        raise RuntimeError(f"visual preview shim no longer matches {rel}")
    return body.replace(old, new, 1)


# Paths answered with demo payloads instead of the production backend.
GET_ROUTES = {
    "/public/home": lambda qs: demo.home_payload(),
    "/public-catalog": lambda qs: demo.catalog_payload((qs.get("shop") or [None])[0]),
    "/public/categories": lambda qs: {"categories": demo.category_registry_rows(), "fallback": False},
    "/public/product-media": lambda qs: demo.PRODUCT_MEDIA,
    "/my-orders": lambda qs: demo.order_history_payload(),
    "/favorites/list": lambda qs: demo.FAVORITES,
    "/seller-products": lambda qs: demo.SELLER_PRODUCTS,
    "/seller-orders": lambda qs: demo.SELLER_ORDERS,
    "/seller-returns/list": lambda qs: {"items": [], "total": 0},
    "/seller-product-variants": lambda qs: {"items": []},
    "/seller-analytics": lambda qs: demo.SELLER_ANALYTICS,
    "/seller/taxonomy": lambda qs: demo.seller_taxonomy_payload(),
    "/seller/profile": lambda qs: demo.SELLER_PROFILE,
    "/shop-subscriptions/status": lambda qs: demo.SUBSCRIPTION_STATUS,
    "/notification-preferences": lambda qs: {"email": True, "push": True},
    "/heartbeat": lambda qs: {"ok": True, "ts": int(time.time())},
    "/track-event": lambda qs: {"ok": True},
}

MUTATING_OK = {"/track-event", "/heartbeat", "/favorites/list", "/reviews/public"}


def demo_error(code: str, message: str) -> dict:
    return {"ok": False, "error": message, "code": code}


class PreviewHandler(BaseHTTPRequestHandler):
    server_version = "DZVisualPreview/1.0"
    protocol_version = "HTTP/1.1"

    # --- helpers ---------------------------------------------------------
    def send_bytes(self, status: int, body: bytes, content_type: str, extra: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if extra:
            for key, value in extra.items():
                self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_bytes(status, body, "application/json; charset=utf-8")

    def is_real_telegram(self) -> bool:
        agent = self.headers.get("User-Agent", "")
        return "telegram" in agent.lower()

    # --- request routing --------------------------------------------------
    def do_HEAD(self) -> None:
        self.do_GET()

    def do_GET(self) -> None:
        try:
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)

            if path in ("/", "/index.html", "/webapp", "/webapp/"):
                self.serve_static("/webapp/index.html")
                return
            if path == "/telegram-web-app.js" or path.endswith("/js/telegram-web-app.js"):
                if self.is_real_telegram():
                    self.send_response(302)
                    self.send_header("Location", OFFICIAL_TELEGRAM_SCRIPT_URL)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                else:
                    self.send_bytes(
                        200, STUB_TELEGRAM_SCRIPT.encode("utf-8"),
                        "application/javascript; charset=utf-8",
                    )
                return
            if path in GET_ROUTES:
                # Small latency so the UI loading states are visible like in production.
                time.sleep(0.15)
                self.send_json(GET_ROUTES[path](query))
                return
            if path.startswith("/public/product/") and path.endswith(".json"):
                product_id = int(path.rsplit("/", 1)[-1].split(".")[0])
                self.send_json(demo.product_payload(product_id))
                return
            if path.startswith("/webapp/"):
                self.serve_static(path)
                return
            if WEBAPP_ROOT.joinpath(path.lstrip("/")).is_file():
                self.serve_static("/webapp" + path)
                return
            self.send_json(demo_error("NOT_FOUND", "Визуальное превью: путь не найден"), 404)
        except BrokenPipeError:
            pass
        except Exception as exc:  # pragma: no cover - server safety net
            self.log_message("error: %r", exc)
            try:
                self.send_json(demo_error("PREVIEW_ERROR", str(exc)), 500)
            except Exception:
                pass

    def do_POST(self) -> None:
        try:
            length = int(self.headers.get("Content-Length") or 0)
            raw_body = self.rfile.read(length) if length else b""
            path = urlparse(self.path).path
            if path == "/reviews/public":
                self.send_json({
                    "ok": True, "summaries": {}, "seller_summary": None, "reviews": [],
                })
                return
            if path in MUTATING_OK:
                self.send_json({"ok": True})
                return
            self.send_json(
                demo_error("PREVIEW_DEMO", "Визуальное превью: запись не поддерживается"),
                501,
            )
        except BrokenPipeError:
            pass
        except Exception as exc:  # pragma: no cover
            self.send_json(demo_error("PREVIEW_ERROR", str(exc)), 500)

    # --- static files -----------------------------------------------------
    def resolve_webapp_path(self, path: str) -> Path | None:
        rel = path[len("/webapp/"):] if path.startswith("/webapp/") else path.lstrip("/")
        rel = posixpath.normpath(rel)
        if rel.startswith("..") or rel in ("", "."):
            return WEBAPP_ROOT / "index.html"
        resolved = (WEBAPP_ROOT / rel).resolve()
        if WEBAPP_ROOT not in resolved.parents and resolved != WEBAPP_ROOT:
            return None
        if not resolved.is_file():
            return None
        return resolved

    def serve_static(self, path: str) -> None:
        resolved = self.resolve_webapp_path(path)
        if resolved is None:
            self.send_json(demo_error("NOT_FOUND", "Визуальное превью: файл не найден"), 404)
            return
        if resolved == (WEBAPP_ROOT / "js" / "config.js").resolve():
            self.serve_config()
            return
        content_type = mimetypes.guess_type(str(resolved))[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in ("application/javascript", "application/json"):
            content_type += "; charset=utf-8"
        body = resolved.read_bytes()
        extra = {}
        if resolved.suffix in (".html", ".js"):
            for old, new in TELEGRAM_SRC_REPLACEMENTS:
                body = body.replace(old, new)
            body = re.sub(
                rb"https://afuqlhopqxuxiyrmckwo\.supabase\.co/storage/v1/object/public/products/categories/[^\"'\s?]*",
                lambda m: ("/assets/categories/" + CATEGORY_IMAGE_MAP.get(
                    next((key for key in CATEGORY_IMAGE_MAP if key.encode() in m.group(0)), "clothes")
                )).encode(),
                body,
            )
        if resolved.suffix == ".js":
            try:
                rel = resolved.relative_to(WEBAPP_ROOT).as_posix()
            except ValueError:
                rel = ""
            body = apply_script_shim(rel, body)
        if resolved.suffix == ".html":
            body = body.replace(
                b"'https://nevo-api.twc1.net'", b"window.location.origin"
            ).replace(
                b"SUPABASE_URL: 'https://afuqlhopqxuxiyrmckwo.supabase.co'",
                b"SUPABASE_URL: window.location.origin",
            ).replace(
                b"'sb_publishable_l0eJswsN_g_DJb5vWelysw_EA55hkpd'", b"''"
            )
            extra["Content-Security-Policy"] = CSP
        self.send_bytes(200, body, content_type, extra)

    def serve_config(self) -> None:
        body = (WEBAPP_ROOT / "js" / "config.js").read_bytes()
        for old, new in CONFIG_OVERRIDE_REPLACEMENTS:
            body = body.replace(old, new)
        self.send_bytes(200, body, "application/javascript; charset=utf-8")

    def log_message(self, fmt: str, *args) -> None:  # quiet default
        if VERBOSE.get("on"):
            sys.stderr.write("[preview] %s\n" % (fmt % args))


VERBOSE = {"on": False}


def main() -> int:
    parser = argparse.ArgumentParser(description="DZ visual preview server (demo data, no external calls)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8081)
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--certfile", help="TLS certificate (optional HTTPS mode)")
    parser.add_argument("--keyfile", help="TLS private key (optional HTTPS mode)")
    args = parser.parse_args()
    VERBOSE["on"] = args.verbose

    if not WEBAPP_ROOT.is_dir():
        print(f"webapp/ not found at {WEBAPP_ROOT}", file=sys.stderr)
        return 1

    server = ThreadingHTTPServer((args.host, args.port), PreviewHandler)
    scheme = "http"
    if args.certfile and args.keyfile:
        import ssl
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(args.certfile, args.keyfile)
        server.socket = context.wrap_socket(server.socket, server_side=True)
        scheme = "https"
    print("=" * 64)
    print("DZ VISUAL PREVIEW — DEMO MODE")
    print(f"Serving: {WEBAPP_ROOT}")
    print(f"Open:    {scheme}://{args.host}:{args.port}/webapp/index.html")
    print("API:     demo payloads only; no Supabase/nevo-api traffic (CSP enforced)")
    print("Telegram stub: served OUTSIDE Telegram only; real Telegram clients")
    print(f"               are redirected to {OFFICIAL_TELEGRAM_SCRIPT_URL}")
    print("Demo ids: seller=900001, user=900001 (test data)")
    print("=" * 64)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
