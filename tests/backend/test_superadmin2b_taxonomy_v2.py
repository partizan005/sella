from __future__ import annotations

import re
import unittest
from pathlib import Path

from bot.category_control_service import (
    PRODUCT_TYPES,
    normalize_product_type,
)


ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "sql" / "20260918200009_superadmin2b_taxonomy_management_v2.sql"


class Superadmin2BTaxonomyV2Contracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8")
        cls.normalized = re.sub(r"\s+", " ", cls.sql.lower())

    def test_product_type_is_no_deploy_behavior_authority(self):
        sql = self.normalized
        self.assertIn("add column if not exists product_type text not null default 'generic'", sql)
        for value in ("generic", "clothes", "shoes", "accessories", "beauty", "perfume"):
            self.assertIn(f"'{value}'", sql)
            self.assertIn(value, PRODUCT_TYPES)
            self.assertEqual(normalize_product_type(value), value)

    def test_subcategory_table_is_server_only_and_soft_archivable(self):
        sql = self.normalized
        self.assertIn("create table if not exists public.marketplace_subcategories", sql)
        self.assertIn("primary key (category_code, title)", sql)
        self.assertIn("archived_at timestamptz", sql)
        self.assertIn("alter table public.marketplace_subcategories enable row level security", sql)
        self.assertIn("create policy marketplace_subcategories_deny_all", sql)
        self.assertRegex(sql, r"revoke all .* public\.marketplace_subcategories from public, anon, authenticated")
        self.assertRegex(sql, r"grant .* public\.marketplace_subcategories to service_role")

    def test_all_52_previous_seller_subcategories_are_seeded(self):
        sql = self.sql
        expected = {
            "clothes": [
                "Платья","Рубашки","Футболки","Брюки","Юбки","Куртки","Пальто","Пуховики",
                "Свитеры","Худи","Костюмы","Бельё","Спортивная","Домашняя одежда","Пижамы",
                "Халаты","Хиджабы","Абайи","Платки","Никабы","Туники"
            ],
            "shoes": [
                "Кроссовки","Ботинки","Туфли","Сандалии","Босоножки","Сланцы","Сапоги",
                "Тапочки","Домашняя обувь","Балетки"
            ],
            "accessories": [
                "Сумки","Кошельки","Рюкзаки","Ремни","Шапки","Шарфы","Перчатки","Украшения","Часы","Очки"
            ],
            "beauty": ["Уход за лицом","Уход за телом","Макияж","Уход за волосами","Маникюр","Парфюм для тела"],
            "perfume": ["Женский","Мужской","Унисекс","Селективная","Арабская"],
        }
        self.assertEqual(sum(map(len, expected.values())), 52)
        for category, titles in expected.items():
            for title in titles:
                self.assertIn(f"('{category}', '{title}'", sql)

    def test_products_receive_canonical_composite_fk_and_index(self):
        sql = self.normalized
        self.assertIn("foreign key (category, subcategory)", sql)
        self.assertIn("references public.marketplace_subcategories(category_code, title)", sql)
        self.assertIn("on update cascade", sql)
        self.assertIn("on delete restrict", sql)
        self.assertIn("validate constraint products_marketplace_subcategory_fkey", sql)
        self.assertIn("create index if not exists products_category_subcategory_idx", sql)

    def test_product_mutations_validate_taxonomy_pair(self):
        create_source = (ROOT / "bot/fastapi_product_create_service.py").read_text(encoding="utf-8")
        update_source = (ROOT / "bot/fastapi_product_update_service.py").read_text(encoding="utf-8")
        for source in (create_source, update_source):
            self.assertIn("require_assignable_taxonomy_sync", source)
            self.assertNotIn('subcategory = str(data.get("subcategory")', source)

    def test_seller_and_buyer_use_different_taxonomy_views(self):
        routes = (ROOT / "bot/fastapi_category_control.py").read_text(encoding="utf-8")
        service = (ROOT / "bot/category_control_service.py").read_text(encoding="utf-8")
        self.assertIn('"/seller/taxonomy"', routes)
        self.assertIn("list_seller_taxonomy_sync", routes)
        self.assertIn("list_public_categories_sync", routes)
        self.assertIn("available_count <= 0", service)
        self.assertIn("require_visible=True", service)

    def test_new_category_behavior_does_not_depend_on_category_code(self):
        size_policy = (ROOT / "bot/fastapi_product_size_policy.py").read_text(encoding="utf-8")
        seller_size = (ROOT / "webapp/js/stage16-5-seller-size-fit.js").read_text(encoding="utf-8")
        buyer_size = (ROOT / "webapp/js/dz-buyer-size-fit.js").read_text(encoding="utf-8")
        self.assertIn('data.get("product_type")', size_policy)
        self.assertIn("productTypeForCategory", seller_size)
        self.assertIn("DZ_TAXONOMY_REGISTRY", buyer_size)

    def test_category_and_subcategory_archive_are_non_destructive(self):
        service = (ROOT / "bot/category_control_service.py").read_text(encoding="utf-8")
        self.assertIn("CATEGORY_HAS_PRODUCTS", service)
        self.assertIn("SUBCATEGORY_HAS_PRODUCTS", service)
        self.assertIn('"archived_at": now', service)
        self.assertNotIn('.delete()', service)


if __name__ == "__main__":
    unittest.main()
