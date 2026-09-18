from __future__ import annotations

import unittest
from pathlib import Path

from bot.category_control_service import (
    CategoryControlError,
    FALLBACK_CATEGORIES,
    category_is_visible_sync,
    list_public_categories_sync,
    public_visible_category_codes_sync,
    require_assignable_category_sync,
)


ROOT = Path(__file__).resolve().parents[2]


class _Response:
    def __init__(self, data, count=None):
        self.data = data
        self.count = count


class _Query:
    def __init__(self, *, data=None, error=None):
        self._data = data
        self._error = error

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, *_args, **_kwargs):
        return self

    def in_(self, *_args, **_kwargs):
        return self

    def is_(self, *_args, **_kwargs):
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def range(self, *_args, **_kwargs):
        return self

    def execute(self):
        if self._error:
            raise self._error
        return _Response(self._data)


class _Client:
    def __init__(self, *, tables=None, error=None):
        self._tables = tables or {}
        self._error = error

    def table(self, name):
        return _Query(data=self._tables.get(name, []), error=self._error)


class Launch3A2TaxonomyAuthorityContracts(unittest.TestCase):
    def test_successful_empty_taxonomy_is_respected_instead_of_fallback(self):
        categories, fallback = list_public_categories_sync(_Client())
        self.assertEqual(categories, [])
        self.assertFalse(fallback)

    def test_database_failure_keeps_current_five_as_presentation_fallback(self):
        categories, fallback = list_public_categories_sync(
            _Client(error=RuntimeError("taxonomy unavailable"))
        )
        self.assertTrue(fallback)
        self.assertEqual(
            [row["code"] for row in categories],
            [row["code"] for row in FALLBACK_CATEGORIES],
        )

    def test_buyer_visibility_authority_fails_closed_when_taxonomy_is_unavailable(self):
        codes, fallback = public_visible_category_codes_sync(
            _Client(error=RuntimeError("taxonomy unavailable"))
        )
        self.assertTrue(fallback)
        self.assertEqual(codes, set())
        self.assertFalse(
            category_is_visible_sync(
                _Client(error=RuntimeError("taxonomy unavailable")),
                "clothes",
            )
        )

    def test_seller_assignment_fails_closed_when_taxonomy_is_unavailable(self):
        with self.assertRaises(CategoryControlError) as raised:
            require_assignable_category_sync(
                _Client(error=RuntimeError("taxonomy unavailable")),
                "clothes",
            )
        self.assertEqual(raised.exception.code, "CATEGORY_UNAVAILABLE")

    def test_seller_create_and_update_use_server_taxonomy_authority(self):
        create_source = (ROOT / "bot/fastapi_product_create_service.py").read_text(encoding="utf-8")
        update_source = (ROOT / "bot/fastapi_product_update_service.py").read_text(encoding="utf-8")
        self.assertIn("require_assignable_taxonomy_sync", create_source)
        self.assertIn("require_assignable_taxonomy_sync", update_source)
        self.assertNotIn('subcategory = str(data.get("subcategory")', create_source)
        self.assertNotIn('subcategory = str(data.get("subcategory")', update_source)

    def test_public_catalog_and_product_media_enforce_taxonomy_visibility(self):
        read_source = (ROOT / "bot/fastapi_read_service.py").read_text(encoding="utf-8")
        self.assertIn("public_visible_category_codes_sync", read_source)
        self.assertIn("public_enabled_subcategory_keys_sync", read_source)
        self.assertIn('"id,seller_id,category,subcategory,colors,color_media,extra_fields"', read_source)


if __name__ == "__main__":
    unittest.main()
