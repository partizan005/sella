#!/usr/bin/env python3
"""Public, credential-free NEVO production smoke check.

This checks only public release surfaces after deployment. It does not replace
Telegram-authenticated buyer, seller, or superadmin manual smoke testing.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

DEFAULT_FRONTEND = "https://sella-chi.vercel.app"
DEFAULT_BACKEND = "https://nevo-api.twc1.net"
USER_AGENT = "DZ-Release-Smoke/17.8"


def fetch(
    url: str,
    timeout: float,
    request_id: str = "",
) -> tuple[int, bytes, str, dict[str, str]]:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
        "Cache-Control": "no-cache",
    }
    if request_id:
        headers["X-Request-ID"] = request_id
    request = urllib.request.Request(
        url,
        headers=headers,
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return (
            response.status,
            response.read(),
            response.headers.get("Content-Type", ""),
            {key.lower(): value for key, value in response.headers.items()},
        )


def require(condition: bool, message: str, failures: list[str]) -> None:
    if not condition:
        failures.append(message)


def main() -> int:
    parser = argparse.ArgumentParser(description="Check public NEVO release endpoints after deployment.")
    parser.add_argument("--frontend", default=DEFAULT_FRONTEND)
    parser.add_argument("--backend", default=DEFAULT_BACKEND)
    parser.add_argument("--timeout", type=float, default=15.0)
    args = parser.parse_args()

    frontend = args.frontend.rstrip("/")
    backend = args.backend.rstrip("/")
    failures: list[str] = []

    pages = [
        ("buyer", f"{frontend}/index.html", 'data-build="3C.34.0-release-security-gate"'),
        ("seller admin", f"{frontend}/admin.html", 'data-admin-ui="3C.18.0-native-cleanup"'),
        ("superadmin", f"{frontend}/superadmin.html", 'data-build="3C.22.0-native-cleanup"'),
    ]

    for label, url, marker in pages:
        try:
            status, body, content_type, _ = fetch(url, args.timeout)
            text = body.decode("utf-8", errors="replace")
            require(status == 200, f"{label}: HTTP {status}", failures)
            require("text/html" in content_type.lower(), f"{label}: unexpected content type {content_type!r}", failures)
            require(marker in text, f"{label}: expected build marker not found", failures)
            print(f"PASS {label}: {url}")
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            failures.append(f"{label}: request failed: {error}")

    health_url = f"{backend}/health"
    try:
        status, body, content_type, _ = fetch(health_url, args.timeout)
        require(status == 200, f"backend health: HTTP {status}", failures)
        require("json" in content_type.lower(), f"backend health: unexpected content type {content_type!r}", failures)
        payload = json.loads(body.decode("utf-8"))
        require(payload.get("ok") is True, "backend health: ok is not true", failures)
        require(payload.get("service") == "nevo-api", "backend health: unexpected service", failures)
        require(
            payload.get("order_reservations", {}).get("mode") == "atomic-postgres-exact-sku",
            "backend health: atomic exact-SKU reservation contract missing",
            failures,
        )
        require(
            payload.get("database", {}).get("browser_critical_writes") == "denied",
            "backend health: browser critical writes are not denied",
            failures,
        )
        require(
            payload.get("reviews", {}).get("mode") == "verified-order-item-review",
            "backend health: verified review contract missing",
            failures,
        )
        print(f"PASS backend health: {health_url}")
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
        failures.append(f"backend health: request failed or invalid JSON: {error}")

    for label, path in (
        ("backend liveness", "/health/live"),
        ("backend readiness", "/health/ready"),
    ):
        request_id = f"stage17-8-{uuid.uuid4().hex}"
        url = f"{backend}{path}"
        try:
            status, body, content_type, headers = fetch(
                url,
                args.timeout,
                request_id=request_id,
            )
            require(status == 200, f"{label}: HTTP {status}", failures)
            require(
                "json" in content_type.lower(),
                f"{label}: unexpected content type {content_type!r}",
                failures,
            )
            payload = json.loads(body.decode("utf-8"))
            require(payload.get("ok") is True, f"{label}: ok is not true", failures)
            require(
                headers.get("x-request-id") == request_id,
                f"{label}: X-Request-ID was not echoed",
                failures,
            )
            if path == "/health/ready":
                checks = payload.get("checks", {})
                observability = payload.get("observability", {})
                require(payload.get("ready") is True, "backend readiness: ready is not true", failures)
                require(
                    checks.get("database", {}).get("ok") is True,
                    "backend readiness: database is not ready",
                    failures,
                )
                require(
                    checks.get("seller_webhook", {}).get("ok") is True,
                    "backend readiness: seller webhook contract is not ready",
                    failures,
                )
                require(
                    observability.get("structured_logs") is True,
                    "backend readiness: structured logs contract missing",
                    failures,
                )
                require(
                    observability.get("request_id") is True,
                    "backend readiness: request ID contract missing",
                    failures,
                )
                require(
                    observability.get("sentry") in {"enabled", "disabled"},
                    "backend readiness: Sentry state missing",
                    failures,
                )
            print(f"PASS {label}: {url}")
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
            failures.append(f"{label}: request failed or invalid JSON: {error}")

    if failures:
        print("\nLive release smoke: FAILED", file=sys.stderr)
        for failure in failures:
            print(f"- {failure}", file=sys.stderr)
        return 1

    print("\nLive release smoke: PASSED")
    print("Authenticated Telegram buyer/seller/superadmin flows still require the manual checklist.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
