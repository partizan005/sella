from __future__ import annotations

import unittest

from bot.category_control_service import (
    CategoryControlError,
    normalize_category_code,
    public_category_payload,
    validate_category_image_dimensions,
)


class Launch3A1CategoryControlContracts(unittest.TestCase):
    def test_category_code_accepts_stable_safe_codes_only(self):
        self.assertEqual(normalize_category_code("shoes"), "shoes")
        self.assertEqual(normalize_category_code("kids_shoes"), "kids_shoes")
        for invalid in ("", "Shoes", " обувь ", "a", "../shoes", "shoes space"):
            with self.assertRaises(CategoryControlError):
                normalize_category_code(invalid)

    def test_public_payload_exposes_presentation_only(self):
        payload = public_category_payload({
            "code": "shoes",
            "title": "Обувь",
            "summary": "Кроссовки",
            "image_url": "https://example.test/shoes.png",
            "position": 20,
            "is_featured": True,
            "version": 4,
            "created_by_telegram_id": "secret-actor",
            "updated_by_telegram_id": "secret-actor",
        })
        self.assertEqual(payload["code"], "shoes")
        self.assertEqual(payload["version"], 4)
        self.assertNotIn("created_by_telegram_id", payload)
        self.assertNotIn("updated_by_telegram_id", payload)

    def test_category_image_shape_is_squareish_and_bounded(self):
        validate_category_image_dimensions(512, 512)
        validate_category_image_dimensions(1200, 600)
        with self.assertRaises(CategoryControlError):
            validate_category_image_dimensions(255, 512)
        with self.assertRaises(CategoryControlError):
            validate_category_image_dimensions(1400, 600)


if __name__ == "__main__":
    unittest.main()
