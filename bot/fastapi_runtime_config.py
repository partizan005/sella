"""Framework-neutral runtime metadata for the DZ FastAPI migration.

The values in this module mirror the proven aiohttp production defaults. During
migration, regression checks compare them against ``api.py`` so FastAPI cannot
silently drift before cutover.
"""

from __future__ import annotations

import base64
import json
import os

from bot.dz_db_contract import SERVICE_NAME


API_VERSION = "3C.20.8"
MAX_PRODUCT_VARIANTS = 200


def _bounded_int_env(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default
    return max(minimum, min(value, maximum))


def _env_megabytes(name: str, default_mb: int) -> int:
    return _bounded_int_env(name, default_mb, 1, 1024 * 1024) * 1024 * 1024


def _decode_supabase_jwt_role(value: str) -> str:
    try:
        parts = str(value or "").split(".")
        if len(parts) != 3:
            return ""
        payload = parts[1] + "=" * (-len(parts[1]) % 4)
        decoded = base64.urlsafe_b64decode(payload.encode("ascii"))
        data = json.loads(decoded.decode("utf-8"))
        return str(data.get("role") or "").strip().lower()
    except Exception:
        return ""


def supabase_server_key_mode() -> str:
    candidates = (
        ("secret", os.getenv("SUPABASE_SECRET_KEY", "").strip()),
        ("legacy-service-role", os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()),
        ("legacy-supabase-key", os.getenv("SUPABASE_KEY", "").strip()),
    )
    for configured_mode, key in candidates:
        if not key:
            continue
        if key.startswith("sb_secret_"):
            return "secret"
        if key.startswith("sb_publishable_"):
            return "publishable-invalid"
        jwt_role = _decode_supabase_jwt_role(key)
        if jwt_role == "service_role":
            return "legacy-service-role"
        if jwt_role == "anon":
            return "anon-invalid"
        return f"{configured_mode}-unknown"
    return "missing"


def background_worker_config() -> dict[str, int]:
    """Return one authoritative set of housekeeping-worker intervals."""
    return {
        "reservation_sweep_seconds": _bounded_int_env(
            "RESERVATION_SWEEP_SECONDS", 300, 60, 24 * 60 * 60
        ),
        "rate_limit_cleanup_seconds": _bounded_int_env(
            "RATE_LIMIT_CLEANUP_SECONDS", 3600, 900, 7 * 24 * 60 * 60
        ),
        "rate_limit_retention_hours": _bounded_int_env(
            "RATE_LIMIT_RETENTION_HOURS", 48, 24, 720
        ),
        "online_cleanup_seconds": _bounded_int_env(
            "ONLINE_CLEANUP_SECONDS", 3600, 900, 7 * 24 * 60 * 60
        ),
        "online_retention_seconds": _bounded_int_env(
            "ONLINE_RETENTION_SECONDS", 86400, 300, 604800
        ),
    }


def health_payload() -> dict[str, object]:
    product_image_max_bytes = _env_megabytes("PRODUCT_IMAGE_MAX_MB", 3)
    product_video_max_bytes = _env_megabytes("PRODUCT_VIDEO_MAX_MB", 25)
    shop_logo_max_bytes = _env_megabytes("SHOP_LOGO_MAX_MB", 4)
    seller_media_daily_max_bytes = _env_megabytes("SELLER_MEDIA_DAILY_MAX_MB", 250)
    seller_media_total_max_bytes = _env_megabytes("SELLER_MEDIA_TOTAL_MAX_MB", 1024)

    product_video_max_seconds = _bounded_int_env(
        "PRODUCT_VIDEO_MAX_SECONDS", 30, 1, 24 * 60 * 60
    )
    order_reservation_hours = _bounded_int_env("ORDER_RESERVATION_HOURS", 24, 1, 72)
    worker_config = background_worker_config()
    reservation_sweep_seconds = worker_config["reservation_sweep_seconds"]
    rate_limit_cleanup_seconds = worker_config["rate_limit_cleanup_seconds"]
    rate_limit_retention_hours = worker_config["rate_limit_retention_hours"]
    online_window_seconds = _bounded_int_env(
        "ONLINE_WINDOW_SECONDS", 45, 20, 3600
    )
    online_cleanup_seconds = worker_config["online_cleanup_seconds"]
    online_retention_seconds = worker_config["online_retention_seconds"]

    return {
        "ok": True,
        "service": SERVICE_NAME,
        "api_version": API_VERSION,
        "media_limits": {
            "product_images": 5,
            "product_image_max_mb": product_image_max_bytes // (1024 * 1024),
            "product_video_max_mb": product_video_max_bytes // (1024 * 1024),
            "product_video_max_seconds": product_video_max_seconds,
            "shop_logo_max_mb": shop_logo_max_bytes // (1024 * 1024),
            "seller_daily_max_mb": seller_media_daily_max_bytes // (1024 * 1024),
            "seller_total_max_mb": seller_media_total_max_bytes // (1024 * 1024),
        },
        "order_reservations": {
            "hours": order_reservation_hours,
            "sweep_seconds": reservation_sweep_seconds,
            "mode": "atomic-postgres-exact-sku",
        },
        "inventory": {
            "mode": "size-color-sku-matrix+legacy-shared-pools",
            "max_variants_per_product": MAX_PRODUCT_VARIANTS,
        },
        "shops": {
            "slug_uniqueness": "database-trigger+case-insensitive-index",
            "slug_generation": "canonical-base+atomic-suffix",
        },
        "audit_log": {
            "mode": "append-only-service-rpc",
            "browser_access": "denied",
            "privacy": "sanitized-metadata+hashed-ip",
            "viewer": "superadmin-only",
        },
        "media_security": {
            "upload_validation": "declared-mime+magic-bytes+exact-shape",
            "fingerprints": "sha256+size+dimensions-or-duration",
            "ai_source": "registered-owned-supabase-jpeg-only",
            "ai_download": "redirects-disabled+bounded-stream+integrity-check",
            "ai_response": "bounded-json",
        },
        "rate_limits": {
            "backend": "atomic-postgres-fixed-window",
            "fallback": "in-process-emergency",
            "identity": "telegram-first+trusted-proxy-ip",
            "proxy_headers": "trusted-peer-chain-only",
            "response": "json+retry-after",
            "cleanup_seconds": rate_limit_cleanup_seconds,
            "retention_hours": rate_limit_retention_hours,
        },
        "online_presence": {
            "identity": "verified-telegram-user-id",
            "storage": "service-only-postgres-rpc",
            "active_window_seconds": online_window_seconds,
            "heartbeat_seconds": 20,
            "cleanup_seconds": online_cleanup_seconds,
            "retention_seconds": online_retention_seconds,
        },
        "reviews": {
            "mode": "verified-order-item-review",
            "public_reads": "sanitized-backend",
            "editing": "owner-upsert",
            "identity_storage": "telegram-id-text",
            "order_resolution": "order-id-or-checkout-id",
        },
        "database": {
            "server_key_mode": supabase_server_key_mode(),
            "browser_critical_writes": "denied",
            "public_catalog": "backend-sanitized",
        },
        "ui": {
            "review_rating": "interactive-stars",
            "quick_inventory": "size-color-matrix",
            "haptics": "restrained-telegram-native",
            "telegram_session": "awaited-boot-context",
            "viewport": "vertical-swipes-disabled",
            "theme_audit": "buyer-admin-superadmin",
        },
    }
