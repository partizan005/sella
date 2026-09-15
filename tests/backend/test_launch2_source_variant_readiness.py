from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "sql" / "20260915_launch2_source_variant_readiness.sql"


class Launch2SourceVariantReadinessContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8")
        cls.normalized = re.sub(r"\s+", " ", cls.sql.lower())

    def test_seller_read_exposes_source_variant_existence_without_mutating_inventory(self):
        sql = self.normalized
        self.assertIn("create or replace function public.dz_list_seller_returns", sql)
        self.assertIn("'source_variant_exists', source_variant.id is not null", sql)
        self.assertIn("left join public.product_variants source_variant", sql)
        self.assertIn("source_variant.is_unassigned = false", sql)
        self.assertNotIn("update public.product_variants", sql)
        self.assertNotIn("insert into public.inventory_movements", sql)

    def test_read_contract_remains_service_role_only(self):
        sql = self.normalized
        self.assertIn("security definer", sql)
        self.assertIn("set search_path = public, pg_temp", sql)
        self.assertRegex(
            sql,
            r"revoke all on function public\.dz_list_seller_returns\([^;]+ from public, anon, authenticated",
        )
        self.assertRegex(
            sql,
            r"grant execute on function public\.dz_list_seller_returns\([^;]+ to service_role",
        )


if __name__ == "__main__":
    unittest.main()
