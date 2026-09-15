from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "sql" / "20260914_launch2_returns_exchange.sql"


class Launch2ReturnsSQLContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8")
        cls.normalized = re.sub(r"\s+", " ", cls.sql.lower())

    def test_return_tables_have_rls_deny_and_service_role_only_privileges(self):
        sql = self.normalized
        for table in ("return_requests", "return_request_items"):
            self.assertIn(f"alter table public.{table} enable row level security", sql)
            self.assertRegex(sql, rf"create policy {table}_deny_all.*using \(false\).*with check \(false\)")
            self.assertRegex(sql, rf"revoke all on table public\.{table} from anon, authenticated")
            self.assertRegex(sql, rf"grant .* on table public\.{table} to service_role")

    def test_return_request_seller_fk_matches_live_bigint_seller_authority(self):
        sql = self.normalized
        self.assertRegex(
            sql,
            r"seller_id bigint not null references public\.sellers\(id\) on delete restrict",
        )
        self.assertNotRegex(sql, r"seller_id\s+public\.orders\.seller_id%type")
        self.assertNotRegex(sql, r"seller_id integer not null references public\.sellers")
        self.assertIn("request.seller_id::text = p_seller_id", sql)
        self.assertIn("request_snapshot.seller_id::text", sql)
        self.assertIn("where seller.id = order_snapshot.seller_id", sql)

    def test_exchange_snapshot_values_have_non_tautological_bounds(self):
        sql = self.normalized
        self.assertNotIn(
            "or exchange_size is not null or exchange_color is not null",
            sql,
        )
        self.assertIn(
            "exchange_size is null or char_length(btrim(exchange_size)) between 1 and 80",
            sql,
        )
        self.assertIn(
            "exchange_color is null or char_length(btrim(exchange_color)) between 1 and 80",
            sql,
        )

    def test_privileged_functions_are_not_browser_callable_and_fix_search_path(self):
        functions = (
            "dz_list_buyer_returns",
            "dz_list_seller_returns",
            "dz_create_return_request",
            "dz_buyer_return_action",
            "dz_seller_return_action",
        )
        for name in functions:
            self.assertRegex(self.normalized, rf"function public\.{name}\(")
            self.assertRegex(self.normalized, rf"revoke all on function public\.{name}\([^;]+ from public, anon, authenticated")
            self.assertRegex(self.normalized, rf"grant execute on function public\.{name}\([^;]+ to service_role")
        helper = "dz_apply_return_inventory_movement"
        self.assertRegex(self.normalized, rf"revoke all on function public\.{helper}\([^;]+ from public, anon, authenticated")
        self.assertNotRegex(self.normalized, rf"grant execute on function public\.{helper}\([^;]+ to service_role")
        self.assertNotRegex(self.normalized, r"security definer set search_path\s*=\s*public(?:\s|\$)")
        self.assertGreaterEqual(self.normalized.count("set search_path = public, pg_temp"), 6)

    def test_quantity_and_idempotency_are_serialized_at_database_authority(self):
        sql = self.normalized
        self.assertIn("unique (buyer_telegram_id, idempotency_key)", sql)
        self.assertIn("'dz:return:create:'", sql)
        self.assertRegex(
            sql,
            r"pg_advisory_xact_lock\(\s*hashtextextended\(\s*'dz:return:create:'\s*\|\|\s*p_buyer_telegram_id\s*\|\|\s*':'\s*\|\|\s*p_idempotency_key::text",
        )
        self.assertRegex(sql, r"from public\.orders .* for update")
        self.assertIn("quantity_already_requested", sql)
        self.assertIn("dz_error:return_quantity_exceeded", sql)
        signature = re.search(
            r"create or replace function public\.dz_create_return_request\((.*?)\) returns jsonb",
            sql,
        )
        self.assertIsNotNone(signature)
        self.assertNotIn("p_product_id", signature.group(1))
        self.assertNotIn("p_unit_price", signature.group(1))

    def test_idempotency_replay_binds_reason_payload(self):
        sql = self.normalized
        self.assertRegex(
            sql,
            r"existing_request\.reason_code\s*<>\s*btrim\(p_reason_code\)",
        )
        self.assertRegex(
            sql,
            r"coalesce\(existing_request\.reason_text,\s*''\)\s*<>\s*btrim\(coalesce\(p_reason_text,\s*''\)\)",
        )

    def test_buyer_and_seller_scope_every_database_read_and_mutation(self):
        sql = self.normalized
        self.assertIn("where request.buyer_telegram_id = p_buyer_telegram_id", sql)
        self.assertIn("where request.seller_id::text = p_seller_id", sql)
        self.assertRegex(
            sql,
            r"where request\.id = p_return_request_id and request\.buyer_telegram_id = p_buyer_telegram_id for update",
        )
        self.assertRegex(
            sql,
            r"where request\.id = p_return_request_id and request\.seller_id::text = p_seller_id for update",
        )
        self.assertIn(
            "order_snapshot.buyer_telegram_id::text <> p_buyer_telegram_id",
            sql,
        )

    def test_partial_quantity_reserves_active_and_completed_units(self):
        sql = self.normalized
        self.assertIn("purchased_quantity - quantity_already_requested < p_quantity", sql)
        self.assertIn("request.status not in ('rejected', 'cancelled')", sql)
        self.assertIn("check (quantity > 0)", sql)

    def test_exchange_inventory_is_atomic_idempotent_and_same_product_only(self):
        sql = self.normalized
        self.assertIn("exchange_variant_unavailable", sql)
        self.assertIn("exchange_target_reserved", sql)
        self.assertIn("exchange_target_released", sql)
        self.assertIn("return_received_restock", sql)
        self.assertRegex(sql, r"on conflict \(movement_key\) do nothing")
        self.assertRegex(sql, r"from public\.product_variants .* for update")
        self.assertIn("perform public.nevo_refresh_product_inventory", sql)
        self.assertIn("perform pg_advisory_xact_lock", sql)
        self.assertIn("from public.product_variant_catalog variant", sql)
        self.assertIn("variant.product_id = product_id_value", sql)
        self.assertIn("dz_error:exchange_same_variant", sql)
        self.assertNotRegex(sql, r"movement_type\s+in\s*\([^)]*return")

    def test_inventory_mutations_follow_shared_stock_pool_authority(self):
        sql = self.normalized
        self.assertIn("create or replace function public.dz_apply_return_inventory_movement", sql)
        self.assertIn("if variant_snapshot.stock_pool_id is not null then", sql)
        self.assertIn("where pool.id = variant_snapshot.stock_pool_id", sql)
        self.assertIn("where id = stock_source_snapshot.id", sql)
        self.assertRegex(
            sql,
            r"'target_stock',\s*case\s+when variant\.stock_pool_id is not null\s+then coalesce\(pool\.stock, 0\)\s+else variant\.stock end",
        )

    def test_buyer_cancellation_stops_once_the_item_has_been_handed_over(self):
        self.assertRegex(
            self.normalized,
            r"if request_snapshot\.status not in \(\s*'requested',\s*'approved'\s*\) then\s*raise exception 'dz_error:return_action_not_allowed'",
        )

    def test_restock_occurs_only_after_receipt_and_only_for_restock_disposition(self):
        sql = self.normalized
        self.assertEqual(sql.count("update public.product_variants set stock"), 1)
        self.assertRegex(
            sql,
            r"elsif p_action = 'mark_received' then.*if request_snapshot\.status <> 'return_in_transit'.*if p_restock_disposition = 'restock' then.*perform public\.dz_apply_return_inventory_movement",
        )
        self.assertIn("'return_received_restock'", sql)
        self.assertIn("restock_disposition in ('pending', 'restock', 'non_sellable')", sql)

    def test_orders_stay_done_and_completed_at_is_set_once(self):
        sql = self.normalized
        self.assertIn("add column if not exists completed_at timestamptz", sql)
        self.assertIn("new.completed_at := coalesce(old.completed_at, now())", sql)
        self.assertNotRegex(sql, r"update public\.orders set status\s*=")
        self.assertNotIn("return_in_transit'::", sql)

    def test_launch1_shipments_are_extended_without_replacing_outbound_owner(self):
        sql = self.normalized
        self.assertIn("add column if not exists return_request_id uuid", sql)
        self.assertIn("shipments_return_request_direction_idx", sql)
        self.assertNotIn("drop index shipments_one_outbound_per_order_idx", sql)
        self.assertNotIn("create or replace function public.dz_sync_ozon_outbound_shipment", sql)
        self.assertIn("'return_to_seller', 'manual'", sql)
        self.assertIn("'exchange_to_buyer', 'manual'", sql)
        self.assertRegex(
            sql,
            r"unique index shipments_return_request_direction_idx .* where return_request_id is not null",
        )

    def test_refund_is_a_two_party_assertion_without_payment_provider_calls(self):
        sql = self.normalized
        self.assertIn("refund_status = 'seller_marked_refunded'", sql)
        self.assertIn("refund_status = 'buyer_confirmed'", sql)
        self.assertIn("refund_status = 'disputed'", sql)
        self.assertNotIn("platega", sql)


if __name__ == "__main__":
    unittest.main()
