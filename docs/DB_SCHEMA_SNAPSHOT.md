# DZ production database — schema snapshot

Captured 2026-12-04 from Supabase project
`afuqlhopqxuxiyrmckwo` (`partizan005 DZ`, region eu-west-2, Postgres 17).

## Scope and limits

Read-only inventory taken through the PostgREST data API. It lists every table
exposed by the API, its columns with Postgres types, primary and foreign keys,
current row counts, and every callable function with its arguments.

The API cannot report: `DEFAULT` expressions, `CHECK` and `UNIQUE` constraints,
indexes, triggers, RLS policies, grants, sequence state and function bodies.
A database cannot be rebuilt from this file. For a byte-exact copy run
`pg_dump --schema-only` with the connection string from
Supabase → Project Settings → Database.

Tables and views: **31**. Functions: **50**.

## Tables

### api_rate_limits — 114 rows

| Column | Type | Key |
|---|---|---|
| `scope` | text | PK |
| `subject_hash` | text | PK |
| `window_started_at` | timestamp with time zone | PK |
| `window_seconds` | integer | PK |
| `request_count` | integer |  |
| `expires_at` | timestamp with time zone |  |

### audit_logs — 305 rows

| Column | Type | Key |
|---|---|---|
| `id` | bigint | PK |
| `created_at` | timestamp with time zone |  |
| `actor_telegram_id` | text |  |
| `actor_role` | text |  |
| `seller_id` | text |  |
| `action` | text |  |
| `entity_type` | text |  |
| `entity_id` | text |  |
| `outcome` | text |  |
| `request_id` | text |  |
| `ip_hash` | text |  |
| `metadata` | jsonb |  |

### buyer_notification_preferences — 0 rows

| Column | Type | Key |
|---|---|---|
| `telegram_id` | text | PK |
| `order_updates_enabled` | boolean |  |
| `updated_at` | timestamp with time zone |  |

### buyer_profiles — 0 rows

| Column | Type | Key |
|---|---|---|
| `telegram_id` | text | PK |
| `phone` | text |  |
| `address` | text |  |
| `name` | text |  |
| `created_at` | timestamp with time zone |  |
| `updated_at` | timestamp with time zone |  |

### control_media_assets — 1 rows

| Column | Type | Key |
|---|---|---|
| `id` | uuid | PK |
| `kind` | text |  |
| `bucket` | text |  |
| `object_path` | text |  |
| `public_url` | text |  |
| `mime_type` | text |  |
| `size_bytes` | bigint |  |
| `sha256` | text |  |
| `width` | integer |  |
| `height` | integer |  |
| `created_by_telegram_id` | text |  |
| `created_at` | timestamp with time zone |  |
| `deleted_at` | timestamp with time zone |  |

### dz_bot_ui_settings — 1 rows

| Column | Type | Key |
|---|---|---|
| `id` | text | PK |
| `emoji_ids` | jsonb |  |
| `updated_by` | text |  |
| `created_at` | timestamp with time zone |  |
| `updated_at` | timestamp with time zone |  |

### dz_runtime_leases — 1 rows

| Column | Type | Key |
|---|---|---|
| `lease_name` | text | PK |
| `owner_id` | uuid |  |
| `acquired_at` | timestamp with time zone |  |
| `heartbeat_at` | timestamp with time zone |  |
| `lease_until` | timestamp with time zone |  |

### favorites — 0 rows

| Column | Type | Key |
|---|---|---|
| `id` | bigint | PK |
| `telegram_id` | text |  |
| `product_id` | bigint |  |
| `created_at` | timestamp with time zone |  |

### home_banners — 4 rows

| Column | Type | Key |
|---|---|---|
| `id` | uuid | PK |
| `kicker` | text |  |
| `title` | text |  |
| `subtitle` | text |  |
| `image_url` | text |  |
| `media_asset_id` | uuid | FK → control_media_assets.id |
| `cta_label` | text |  |
| `target_type` | text |  |
| `target_value` | text |  |
| `position` | integer |  |
| `is_active` | boolean |  |
| `starts_at` | timestamp with time zone |  |
| `ends_at` | timestamp with time zone |  |
| `version` | integer |  |
| `created_by_telegram_id` | text |  |
| `updated_by_telegram_id` | text |  |
| `created_at` | timestamp with time zone |  |
| `updated_at` | timestamp with time zone |  |
| `archived_at` | timestamp with time zone |  |
| `audience` | text |  |

### home_promo_settings — 4 rows

| Column | Type | Key |
|---|---|---|
| `id` | text | PK |
| `is_enabled` | boolean |  |
| `eyebrow` | text |  |
| `headline_prefix` | text |  |
| `subtitle` | text |  |
| `cta_label` | text |  |
| `min_discount_percent` | smallint |  |
| `min_product_count` | smallint |  |
| `product_limit` | smallint |  |
| `starts_at` | timestamp with time zone |  |
| `ends_at` | timestamp with time zone |  |
| `version` | integer |  |
| `created_by_telegram_id` | text |  |
| `updated_by_telegram_id` | text |  |
| `created_at` | timestamp with time zone |  |
| `updated_at` | timestamp with time zone |  |
| `audience` | text |  |

### inventory_movements — 0 rows

| Column | Type | Key |
|---|---|---|
| `id` | uuid | PK |
| `movement_key` | text |  |
| `checkout_id` | text |  |
| `order_id` | text |  |
| `seller_id` | text |  |
| `product_id` | text |  |
| `variant_size` | text |  |
| `variant_color` | text |  |
| `stock_scope` | text |  |
| `movement_type` | text |  |
| `quantity_delta` | integer |  |
| `stock_before` | integer |  |
| `stock_after` | integer |  |
| `reason` | text |  |
| `created_at` | timestamp with time zone |  |

### marketplace_categories — 5 rows

| Column | Type | Key |
|---|---|---|
| `code` | text | PK |
| `title` | text |  |
| `summary` | text |  |
| `image_url` | text |  |
| `media_asset_id` | uuid | FK → control_media_assets.id |
| `position` | integer |  |
| `is_visible` | boolean |  |
| `is_featured` | boolean |  |
| `version` | integer |  |
| `created_by_telegram_id` | text |  |
| `updated_by_telegram_id` | text |  |
| `created_at` | timestamp with time zone |  |
| `updated_at` | timestamp with time zone |  |
| `archived_at` | timestamp with time zone |  |
| `product_type` | text |  |

### marketplace_subcategories — 52 rows

| Column | Type | Key |
|---|---|---|
| `category_code` | text | PK, FK → marketplace_categories.code |
| `title` | text | PK |
| `position` | integer |  |
| `is_visible` | boolean |  |
| `version` | integer |  |
| `created_by_telegram_id` | text |  |
| `updated_by_telegram_id` | text |  |
| `created_at` | timestamp with time zone |  |
| `updated_at` | timestamp with time zone |  |
| `archived_at` | timestamp with time zone |  |

### media_assets — 14 rows

| Column | Type | Key |
|---|---|---|
| `id` | uuid | PK |
| `seller_id` | text |  |
| `bucket` | text |  |
| `object_path` | text |  |
| `kind` | text |  |
| `mime_type` | text |  |
| `size_bytes` | bigint |  |
| `created_at` | timestamp with time zone |  |
| `deleted_at` | timestamp with time zone |  |
| `sha256` | text |  |
| `width` | integer |  |
| `height` | integer |  |
| `duration_seconds` | numeric |  |

### nevo_bot_ui_settings — 1 rows

| Column | Type | Key |
|---|---|---|
| `id` | text | PK |
| `emoji_ids` | jsonb |  |
| `updated_by` | text |  |
| `created_at` | timestamp with time zone |  |
| `updated_at` | timestamp with time zone |  |

### nevo_runtime_leases — 1 rows

| Column | Type | Key |
|---|---|---|
| `lease_name` | text | PK |
| `owner_id` | uuid |  |
| `acquired_at` | timestamp with time zone |  |
| `heartbeat_at` | timestamp with time zone |  |
| `lease_until` | timestamp with time zone |  |

### online_users — 1 rows

| Column | Type | Key |
|---|---|---|
| `user_id` | text | PK |
| `last_seen` | timestamp with time zone |  |
| `created_at` | timestamp with time zone |  |

### orders — 0 rows

| Column | Type | Key |
|---|---|---|
| `id` | text | PK |
| `buyer_telegram_id` | text |  |
| `buyer_name` | text |  |
| `buyer_phone` | text |  |
| `buyer_address` | text |  |
| `items` | jsonb |  |
| `total` | integer |  |
| `status` | text |  |
| `seller_id` | integer |  |
| `created_at` | timestamp without time zone |  |
| `delivery_method` | text |  |
| `payment_method` | text |  |
| `checkout_id` | text |  |
| `reservation_expires_at` | timestamp with time zone |  |
| `inventory_state` | text |  |
| `reservation_confirmed_at` | timestamp with time zone |  |
| `inventory_released_at` | timestamp with time zone |  |
| `inventory_release_reason` | text |  |
| `inventory_cycle` | integer |  |
| `completed_at` | timestamp with time zone |  |

### product_events — 47 rows

| Column | Type | Key |
|---|---|---|
| `id` | bigint | PK |
| `product_id` | bigint |  |
| `event_type` | text |  |
| `telegram_id` | text |  |
| `created_at` | timestamp with time zone |  |

### product_variant_catalog — 11 rows

| Column | Type | Key |
|---|---|---|
| `id` | uuid | PK |
| `product_id` | text |  |
| `size` | text |  |
| `color` | text |  |
| `stock` | integer |  |
| `is_unassigned` | boolean |  |
| `stock_pool_id` | uuid | FK → product_variants.id |
| `price_override` | bigint |  |

### product_variants — 11 rows

| Column | Type | Key |
|---|---|---|
| `id` | uuid | PK |
| `product_id` | text |  |
| `seller_id` | text |  |
| `size` | text |  |
| `color` | text |  |
| `size_key` | text |  |
| `color_key` | text |  |
| `stock` | integer |  |
| `is_unassigned` | boolean |  |
| `created_at` | timestamp with time zone |  |
| `updated_at` | timestamp with time zone |  |
| `stock_pool_id` | uuid | FK → product_variants.id |
| `price_override` | bigint |  |

### products — 8 rows

| Column | Type | Key |
|---|---|---|
| `id` | bigint | PK |
| `created_at` | timestamp with time zone |  |
| `name` | text |  |
| `price` | bigint |  |
| `description` | text |  |
| `category` | text |  |
| `icon` | text |  |
| `sizes` | text |  |
| `article` | text |  |
| `seller_id` | bigint | FK → sellers.id |
| `seller_telegram_id` | text |  |
| `seller_username` | text |  |
| `photo` | text |  |
| `photos` | text[] |  |
| `colors` | text |  |
| `specs` | jsonb |  |
| `stock_status` | text |  |
| `brand` | text |  |
| `previous_price` | numeric |  |
| `stock` | integer |  |
| `subcategory` | text |  |
| `size_stock` | jsonb |  |
| `extra_fields` | jsonb |  |
| `is_halal` | boolean |  |
| `video_url` | text |  |
| `price_drop_sent` | boolean |  |
| `variant_inventory_status` | text |  |
| `rating_avg` | numeric |  |
| `reviews_count` | integer |  |
| `color_media` | jsonb |  |

### return_request_items — 0 rows

| Column | Type | Key |
|---|---|---|
| `id` | uuid | PK |
| `return_request_id` | uuid | FK → return_requests.id |
| `order_item_index` | integer |  |
| `product_id` | text |  |
| `product_name` | text |  |
| `source_size` | text |  |
| `source_color` | text |  |
| `quantity` | integer |  |
| `unit_price` | numeric |  |
| `photo` | text |  |
| `exchange_size` | text |  |
| `exchange_color` | text |  |
| `restock_disposition` | text |  |
| `exchange_reserved_at` | timestamp with time zone |  |
| `exchange_released_at` | timestamp with time zone |  |
| `exchange_fulfilled_at` | timestamp with time zone |  |
| `created_at` | timestamp with time zone |  |
| `updated_at` | timestamp with time zone |  |

### return_requests — 0 rows

| Column | Type | Key |
|---|---|---|
| `id` | uuid | PK |
| `idempotency_key` | uuid |  |
| `order_id` | text | FK → orders.id |
| `seller_id` | bigint | FK → sellers.id |
| `buyer_telegram_id` | text |  |
| `request_type` | text |  |
| `reason_code` | text |  |
| `reason_text` | text |  |
| `status` | text |  |
| `refund_status` | text |  |
| `seller_note` | text |  |
| `created_at` | timestamp with time zone |  |
| `updated_at` | timestamp with time zone |  |
| `approved_at` | timestamp with time zone |  |
| `rejected_at` | timestamp with time zone |  |
| `received_at` | timestamp with time zone |  |
| `completed_at` | timestamp with time zone |  |
| `cancelled_at` | timestamp with time zone |  |
| `refund_marked_at` | timestamp with time zone |  |
| `refund_confirmed_at` | timestamp with time zone |  |

### reviews — 0 rows

| Column | Type | Key |
|---|---|---|
| `id` | uuid | PK |
| `product_name` | text |  |
| `buyer_telegram_id` | text |  |
| `stars` | integer |  |
| `comment` | text |  |
| `order_id` | text |  |
| `created_at` | timestamp with time zone |  |
| `product_id` | text |  |
| `seller_id` | text |  |
| `source_order_id` | text |  |
| `author_name` | text |  |
| `verified_purchase` | boolean |  |
| `is_visible` | boolean |  |
| `updated_at` | timestamp with time zone |  |

### seller_payment_transactions — 0 rows

| Column | Type | Key |
|---|---|---|
| `id` | bigint | PK |
| `order_id` | uuid | FK → seller_subscription_orders.id |
| `provider` | text |  |
| `external_transaction_id` | text |  |
| `external_subscription_id` | text |  |
| `amount` | numeric |  |
| `currency` | text |  |
| `status` | text |  |
| `paid_at` | timestamp with time zone |  |
| `metadata` | jsonb |  |
| `created_at` | timestamp with time zone |  |
| `updated_at` | timestamp with time zone |  |
| `payment_method` | text |  |
| `provider_method_code` | integer |  |
| `customer_charge_amount` | numeric |  |
| `provider_fee_percent` | numeric |  |

### seller_subscription_orders — 0 rows

| Column | Type | Key |
|---|---|---|
| `id` | uuid | PK |
| `seller_id` | bigint | FK → sellers.id |
| `telegram_id` | text |  |
| `plan` | text |  |
| `billing_period` | text |  |
| `provider` | text |  |
| `price_amount` | numeric |  |
| `price_currency` | text |  |
| `access_days` | integer |  |
| `terms_version` | text |  |
| `status` | text |  |
| `provider_subscription_id` | text |  |
| `paid_at` | timestamp with time zone |  |
| `applied_at` | timestamp with time zone |  |
| `applied_expires_at` | timestamp with time zone |  |
| `created_at` | timestamp with time zone |  |
| `updated_at` | timestamp with time zone |  |

### sellers — 4 rows

| Column | Type | Key |
|---|---|---|
| `id` | bigint | PK |
| `created_at` | timestamp with time zone |  |
| `name` | text |  |
| `shop_name` | text |  |
| `telegram_id` | text |  |
| `plan` | text |  |
| `active` | boolean |  |
| `slug` | text |  |
| `description` | text |  |
| `status` | text |  |
| `plan_expires_at` | timestamp without time zone |  |
| `logo` | text |  |
| `subscription_expiring_notified_at` | timestamp without time zone |  |
| `subscription_expired_notified_at` | timestamp without time zone |  |
| `username` | text |  |
| `phone` | text |  |
| `instagram` | text |  |
| `delivery_info` | text |  |
| `return_policy` | text |  |
| `rating` | numeric |  |
| `pickup_city` | text |  |
| `pickup_address` | text |  |
| `rating_avg` | numeric |  |
| `reviews_count` | integer |  |

### shipments — 0 rows

| Column | Type | Key |
|---|---|---|
| `id` | uuid | PK |
| `order_id` | text | FK → orders.id |
| `direction` | text |  |
| `provider` | text |  |
| `recipient_name` | text |  |
| `recipient_phone` | text |  |
| `recipient_address` | text |  |
| `declared_value` | bigint |  |
| `provider_reference` | text |  |
| `status` | text |  |
| `created_by_telegram_id` | text |  |
| `handed_over_at` | timestamp with time zone |  |
| `completed_at` | timestamp with time zone |  |
| `created_at` | timestamp with time zone |  |
| `updated_at` | timestamp with time zone |  |
| `return_request_id` | uuid | FK → return_requests.id |

### shop_subscriptions — 0 rows

| Column | Type | Key |
|---|---|---|
| `id` | bigint | PK |
| `telegram_id` | text |  |
| `seller_id` | bigint | FK → sellers.id |
| `created_at` | timestamp with time zone |  |

### store_merchandising — 0 rows

| Column | Type | Key |
|---|---|---|
| `seller_id` | bigint | PK, FK → sellers.id |
| `is_visible` | boolean |  |
| `is_featured` | boolean |  |
| `position` | integer |  |
| `version` | integer |  |
| `created_by_telegram_id` | text |  |
| `updated_by_telegram_id` | text |  |
| `created_at` | timestamp with time zone |  |
| `updated_at` | timestamp with time zone |  |

## Functions

### Active DZ namespace

- `dz_append_audit_log(p_action text, p_actor_role text, p_actor_telegram_id text, p_entity_id text, p_entity_type text, p_ip_hash text, p_metadata jsonb, p_outcome text, p_request_id text, p_seller_id text)`
- `dz_apply_return_inventory_movement(p_movement_key text, p_movement_type text, p_order_id text, p_product_id text, p_quantity_delta integer, p_reason text, p_seller_id text, p_variant_color text, p_variant_size text)`
- `dz_apply_subscription_order(p_order_id uuid, p_paid_at timestamp with time zone = NULL)`
- `dz_attach_platega_transaction(p_amount numeric, p_currency text, p_customer_charge_amount numeric, p_external_transaction_id text, p_metadata jsonb = NULL, p_order_id uuid, p_payment_method text, p_provider_fee_percent numeric, p_provider_method_code integer)`
- `dz_buyer_return_action(p_action text, p_buyer_telegram_id text, p_return_request_id uuid)`
- `dz_claim_runtime_lease(p_lease_name text, p_owner_id uuid, p_ttl_seconds integer)`
- `dz_cleanup_online_users(p_retention_seconds integer)`
- `dz_cleanup_rate_limits(p_max_age_hours integer)`
- `dz_consume_rate_limit(p_cost integer, p_limit integer, p_scope text, p_subject_hash text, p_window_seconds integer)`
- `dz_create_checkout_reservation(p_buyer_name text, p_buyer_phone text, p_buyer_telegram_id text, p_checkout_id text, p_delivery_address text, p_delivery_method text, p_items jsonb, p_payment_method text, p_reservation_hours integer = NULL)`
- `dz_create_return_request(p_buyer_telegram_id text, p_exchange_color text = NULL, p_exchange_size text = NULL, p_idempotency_key uuid, p_order_id text, p_order_item_index integer, p_quantity integer, p_reason_code text, p_reason_text text, p_request_type text)`
- `dz_delete_verified_review(p_buyer_telegram_id text, p_review_id text)`
- `dz_finalize_platega_transaction(p_amount numeric, p_currency text, p_external_transaction_id text, p_order_id uuid, p_paid_at timestamp with time zone = NULL, p_status text)`
- `dz_finalize_telegram_stars_payment(p_amount numeric, p_currency text, p_order_id uuid, p_paid_at timestamp with time zone = NULL, p_provider_payment_charge_id text, p_telegram_id text, p_telegram_payment_charge_id text)`
- `dz_list_buyer_returns(p_buyer_telegram_id text, p_limit integer = NULL, p_offset integer = NULL)`
- `dz_list_seller_returns(p_limit integer = NULL, p_offset integer = NULL, p_seller_id text)`
- `dz_online_user_count(p_window_seconds integer)`
- `dz_register_media_asset(p_bucket text, p_daily_limit_bytes bigint, p_duration_seconds numeric, p_height integer, p_kind text, p_mime_type text, p_object_path text, p_seller_id text, p_sha256 text, p_size_bytes bigint, p_total_limit_bytes bigint, p_width integer)`
- `dz_release_expired_reservations(p_limit integer = NULL)`
- `dz_release_runtime_lease(p_lease_name text, p_owner_id uuid)`
- `dz_renew_runtime_lease(p_lease_name text, p_owner_id uuid, p_ttl_seconds integer)`
- `dz_replace_product_variants(p_colors text, p_product_id text, p_seller_id text, p_sizes text, p_variants jsonb)`
- `dz_save_verified_review(p_buyer_telegram_id text, p_comment text = NULL, p_order_id text, p_product_id text, p_stars integer)`
- `dz_seller_return_action(p_action text, p_actor_telegram_id text, p_note text = NULL, p_restock_disposition text = NULL, p_return_request_id uuid, p_seller_id text)`
- `dz_touch_online_user(p_user_id text)`
- `dz_transition_order_status(p_new_status text, p_order_id text, p_seller_id text)`

### Legacy NEVO namespace

- `nevo_append_audit_log(p_action text, p_actor_role text, p_actor_telegram_id text, p_entity_id text, p_entity_type text, p_ip_hash text, p_metadata jsonb, p_outcome text, p_request_id text, p_seller_id text)`
- `nevo_claim_runtime_lease(p_lease_name text, p_owner_id uuid, p_ttl_seconds integer)`
- `nevo_cleanup_online_users(p_retention_seconds integer)`
- `nevo_cleanup_rate_limits(p_max_age_hours integer)`
- `nevo_consume_rate_limit(p_cost integer, p_limit integer, p_scope text, p_subject_hash text, p_window_seconds integer)`
- `nevo_create_checkout_reservation(p_buyer_name text, p_buyer_phone text, p_buyer_telegram_id text, p_checkout_id text, p_delivery_address text, p_delivery_method text, p_items jsonb, p_payment_method text, p_reservation_hours integer = NULL)`
- `nevo_csv_canonical(csv_value text, expected_value text)`
- `nevo_csv_contains(csv_value text, expected_value text)`
- `nevo_delete_verified_review(p_buyer_telegram_id text, p_review_id text)`
- `nevo_online_user_count(p_window_seconds integer)`
- `nevo_order_status_code(status_value text)`
- `nevo_recalculate_review_aggregates(p_product_id text, p_seller_id text)`
- `nevo_refresh_product_inventory(p_product_id text)`
- `nevo_register_media_asset(p_bucket text, p_daily_limit_bytes bigint, p_duration_seconds numeric, p_height integer, p_kind text, p_mime_type text, p_object_path text, p_seller_id text, p_sha256 text, p_size_bytes bigint, p_total_limit_bytes bigint, p_width integer)`
- `nevo_release_expired_reservations(p_limit integer = NULL)`
- `nevo_release_runtime_lease(p_lease_name text, p_owner_id uuid)`
- `nevo_renew_runtime_lease(p_lease_name text, p_owner_id uuid, p_ttl_seconds integer)`
- `nevo_replace_product_variants(p_colors text, p_product_id text, p_seller_id text, p_sizes text, p_variants jsonb)`
- `nevo_save_verified_review(p_buyer_telegram_id text, p_comment text = NULL, p_order_id text, p_product_id text, p_stars integer)`
- `nevo_slugify(p_value text)`
- `nevo_status_confirms_reservation(status_value text)`
- `nevo_status_is_cancelled(status_value text)`
- `nevo_touch_online_user(p_user_id text)`
- `nevo_transition_order_status(p_new_status text, p_order_id text, p_seller_id text)`

