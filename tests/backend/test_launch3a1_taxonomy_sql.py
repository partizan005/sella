from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "sql" / "20260916055946_launch3a1_marketplace_categories.sql"


class Launch3A1TaxonomySQLContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8")
        cls.normalized = re.sub(r"\s+", " ", cls.sql.lower())

    def test_marketplace_categories_is_server_only_and_versioned(self):
        sql = self.normalized
        self.assertIn("create table if not exists public.marketplace_categories", sql)
        self.assertIn("code text primary key", sql)
        self.assertIn("version integer not null default 1", sql)
        self.assertIn("archived_at timestamptz", sql)
        self.assertIn("alter table public.marketplace_categories enable row level security", sql)
        self.assertIn("create policy marketplace_categories_deny_all", sql)
        self.assertRegex(sql, r"revoke all .* public\.marketplace_categories from public, anon, authenticated")
        self.assertRegex(sql, r"grant .* public\.marketplace_categories to service_role")

    def test_category_code_is_stable_safe_slug_and_featured_requires_visible(self):
        sql = self.normalized
        self.assertIn("code = lower(code)", sql)
        self.assertIn("^[a-z0-9][a-z0-9_-]*$", sql)
        self.assertIn("not is_featured or is_visible", sql)
        self.assertIn("version > 0", sql)

    def test_control_media_adds_category_images_without_weakening_home_banner_rules(self):
        sql = self.normalized
        self.assertRegex(sql, r"kind in \('home_banner', 'category_image'\)")
        self.assertIn("kind = 'home_banner'", sql)
        self.assertIn("width between 1200 and 12000", sql)
        self.assertIn("height between 500 and 12000", sql)
        self.assertIn("kind = 'category_image'", sql)
        self.assertIn("width between 256 and 6000", sql)
        self.assertIn("height between 256 and 6000", sql)
        self.assertIn("width <= height * 2", sql)
        self.assertIn("height <= width * 2", sql)

    def test_only_existing_five_category_codes_are_seeded(self):
        sql = self.normalized
        for code in ("clothes", "shoes", "beauty", "accessories", "perfume"):
            self.assertIn(f"'{code}'", sql)
        self.assertIn("on conflict (code) do nothing", sql)

    def test_product_category_column_and_buyer_routing_are_not_mutated(self):
        sql = self.normalized
        self.assertNotIn("alter table public.products", sql)
        self.assertNotIn("update public.products", sql)


if __name__ == "__main__":
    unittest.main()
