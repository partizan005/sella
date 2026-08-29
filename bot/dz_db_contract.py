"""Canonical DZ names for server-owned PostgreSQL contracts.

Active runtime code must depend only on this DZ namespace. The live database may
temporarily expose legacy compatibility objects during the zero-downtime brand
cutover, but those names are never referenced from active Python code.
"""
from __future__ import annotations

SERVICE_NAME = "dz-api"
DB_ERROR_PREFIX = "DZ_ERROR:"

AUDIT_LOG_RPC = "dz_append_audit_log"
RATE_LIMIT_RPC = "dz_consume_rate_limit"
TOUCH_ONLINE_USER_RPC = "dz_touch_online_user"
SAVE_VERIFIED_REVIEW_RPC = "dz_save_verified_review"
DELETE_VERIFIED_REVIEW_RPC = "dz_delete_verified_review"
ONLINE_USER_COUNT_RPC = "dz_online_user_count"
CREATE_CHECKOUT_RESERVATION_RPC = "dz_create_checkout_reservation"
TRANSITION_ORDER_STATUS_RPC = "dz_transition_order_status"
REPLACE_PRODUCT_VARIANTS_RPC = "dz_replace_product_variants"
REGISTER_MEDIA_ASSET_RPC = "dz_register_media_asset"
RELEASE_EXPIRED_RESERVATIONS_RPC = "dz_release_expired_reservations"
CLEANUP_RATE_LIMITS_RPC = "dz_cleanup_rate_limits"
CLEANUP_ONLINE_USERS_RPC = "dz_cleanup_online_users"
CLAIM_RUNTIME_LEASE_RPC = "dz_claim_runtime_lease"
RENEW_RUNTIME_LEASE_RPC = "dz_renew_runtime_lease"
RELEASE_RUNTIME_LEASE_RPC = "dz_release_runtime_lease"

RUNTIME_LEASES_TABLE = "dz_runtime_leases"
BOT_UI_SETTINGS_TABLE = "dz_bot_ui_settings"
