"""Demo payloads for the DZ visual preview server.

Read-only demo data for local visual checks of the Telegram Mini App without
the production backend. Never used by bot/ or webapp/ runtime code.
"""
from __future__ import annotations

import copy

ASSET_PREFIX = "/assets"

SHOP_ID = 900001
SHOP_SLUG = "preview-shop"
SHOP_NAME = "DZ Visual Preview"

BANNERS = [
    {
        "id": "banner-clothes", "audience": "all",
        "kicker": "DZ Preview", "title": "Одежда и обувь", "subtitle": "Демо-подборка визуального превью DZ.",
        "cta_label": "Смотреть",
        "image_url": f"{ASSET_PREFIX}/banners/hero-clothes.jpg",
        "target_type": "category", "target_value": "clothes",
    },
    {
        "id": "banner-beauty", "audience": "women",
        "kicker": "DZ Preview", "title": "Красота", "subtitle": "Косметика и уход из демо-каталога.",
        "cta_label": "Смотреть",
        "image_url": f"{ASSET_PREFIX}/banners/hero-beauty.jpg",
        "target_type": "category", "target_value": "beauty",
    },
    {
        "id": "banner-perfume", "audience": "men",
        "kicker": "DZ Preview", "title": "Парфюм", "subtitle": "Ароматы из демо-каталога.",
        "cta_label": "Смотреть",
        "image_url": f"{ASSET_PREFIX}/banners/hero-perfume.jpg",
        "target_type": "category", "target_value": "perfume",
    },
]

CATEGORIES = [
    {"id": 1, "code": "clothes", "name": "Одежда", "image": f"{ASSET_PREFIX}/categories/clothes.jpg", "image_url": f"{ASSET_PREFIX}/categories/clothes.jpg", "sort": 1,
     "subcategories": [
         {"id": 11, "code": "hoodies", "name": "Худи и свитшоты", "sort": 1},
         {"id": 12, "code": "outerwear", "name": "Верхняя одежда", "sort": 2},
     ]},
    {"id": 2, "code": "shoes", "name": "Обувь", "image": f"{ASSET_PREFIX}/categories/shoes.jpg", "image_url": f"{ASSET_PREFIX}/categories/shoes.jpg", "sort": 2,
     "subcategories": [
         {"id": 21, "code": "sneakers", "name": "Кроссовки", "sort": 1},
     ]},
    {"id": 3, "code": "beauty", "name": "Красота", "image": f"{ASSET_PREFIX}/categories/beauty.jpg", "image_url": f"{ASSET_PREFIX}/categories/beauty.jpg", "sort": 3,
     "subcategories": [
         {"id": 31, "code": "cosmetics", "name": "Косметика", "sort": 1},
     ]},
    {"id": 4, "code": "perfume", "name": "Парфюм", "image": f"{ASSET_PREFIX}/categories/perfume.jpg", "image_url": f"{ASSET_PREFIX}/categories/perfume.jpg", "sort": 4,
     "subcategories": []},
    {"id": 5, "code": "accessories", "name": "Аксессуары", "image": f"{ASSET_PREFIX}/categories/accessories.jpg", "image_url": f"{ASSET_PREFIX}/categories/accessories.jpg", "sort": 5,
     "subcategories": [
         {"id": 51, "code": "bags", "name": "Сумки", "sort": 1},
     ]},
]


def _variants(sizes, colors, price):
    return [
        {"id": 1000 + index, "product_id": None, "size": size, "color": color,
         "price_override": None, "price": price, "stock": 5, "is_unassigned": False}
        for index, (size, color) in enumerate(
            (size, color) for size in sizes for color in colors
        )
    ]


def _flat_variants():
    rows = []
    for product in PRODUCTS:
        for variant in product["variants"]:
            row = dict(variant)
            row["product_id"] = product["id"]
            rows.append(row)
    return rows


def _seller_ref() -> dict:
    return {
        "id": SHOP_ID, "slug": SHOP_SLUG, "shop_name": SHOP_NAME, "name": SHOP_NAME,
        "active": True, "plan_expires_at": "2099-12-31T00:00:00Z",
        "pickup_city": "Москва", "pickup_address": "Демо-пункт выдачи, 1",
    }


PRODUCTS = [
    {
        "id": 1, "title": "Худи DZ Basic", "name": "Худи DZ Basic",
        "description": "Плотное худи оверсайз с начинкой из футера трёхнитки.",
        "brand": "DZ", "category": "clothes", "subcategory": "hoodies",
        "shop_id": SHOP_ID, "shop_name": SHOP_NAME, "shop_slug": SHOP_SLUG,
        "price": 3490, "previous_price": 4290,
        "photo": f"{ASSET_PREFIX}/products/hoodie.jpg",
        "photos": [f"{ASSET_PREFIX}/products/hoodie.jpg"],
        "sizes": ["S", "M", "L", "XL"], "colors": "чёрный,серый",
        "status": "active", "in_stock": True,
        "sellers": _seller_ref(),
        "variants": _variants(["S", "M", "L", "XL"], ["чёрный", "серый"], 3490),
    },
    {
        "id": 2, "title": "Кроссовки DZ Runner", "name": "Кроссовки DZ Runner",
        "description": "Лёгкие кроссовки для города с амортизирующей подошвой.",
        "brand": "DZ", "category": "shoes", "subcategory": "sneakers",
        "shop_id": SHOP_ID, "shop_name": SHOP_NAME, "shop_slug": SHOP_SLUG,
        "price": 6990, "previous_price": None,
        "photo": f"{ASSET_PREFIX}/products/sneakers.jpg",
        "photos": [f"{ASSET_PREFIX}/products/sneakers.jpg"],
        "sizes": ["39", "40", "41", "42"], "colors": "белый",
        "status": "active", "in_stock": True,
        "sellers": _seller_ref(),
        "variants": _variants(["39", "40", "41", "42"], ["белый"], 6990),
    },
    {
        "id": 3, "title": "Сумка кожаная DZ", "name": "Сумка кожаная DZ",
        "description": "Компактная кожаная сумка через плечо.",
        "brand": "DZ", "category": "accessories", "subcategory": "bags",
        "shop_id": SHOP_ID, "shop_name": SHOP_NAME, "shop_slug": SHOP_SLUG,
        "price": 5490, "previous_price": 6190,
        "photo": f"{ASSET_PREFIX}/products/bag.jpg",
        "photos": [f"{ASSET_PREFIX}/products/bag.jpg"],
        "sizes": ["OS"], "colors": "коричневый",
        "status": "active", "in_stock": True,
        "sellers": _seller_ref(),
        "variants": _variants(["OS"], ["коричневый"], 5490),
    },
    {
        "id": 4, "title": "Парфюм DZ Amber 50 мл", "name": "Парфюм DZ Amber 50 мл",
        "description": "Тёплый амбровый аромат с древесными нотами.",
        "brand": "DZ", "category": "perfume", "subcategory": "",
        "shop_id": SHOP_ID, "shop_name": SHOP_NAME, "shop_slug": SHOP_SLUG,
        "price": 4990, "previous_price": None,
        "photo": f"{ASSET_PREFIX}/products/perfume.jpg",
        "photos": [f"{ASSET_PREFIX}/products/perfume.jpg"],
        "sizes": ["50 мл"], "colors": "",
        "status": "active", "in_stock": True,
        "sellers": _seller_ref(),
        "variants": _variants(["50 мл"], [""], 4990),
    },
    {
        "id": 5, "title": "Набор косметики DZ Glow", "name": "Набор косметики DZ Glow",
        "description": "Сыворотка, крем и патчи в подарочном наборе.",
        "brand": "DZ", "category": "beauty", "subcategory": "cosmetics",
        "shop_id": SHOP_ID, "shop_name": SHOP_NAME, "shop_slug": SHOP_SLUG,
        "price": 2990, "previous_price": 3590,
        "photo": f"{ASSET_PREFIX}/products/cosmetics.jpg",
        "photos": [f"{ASSET_PREFIX}/products/cosmetics.jpg"],
        "sizes": ["OS"], "colors": "",
        "status": "active", "in_stock": True,
        "sellers": _seller_ref(),
        "variants": _variants(["OS"], [""], 2990),
    },
    {
        "id": 6, "title": "Лукбук DZ Fashion", "name": "Лукбук DZ Fashion",
        "description": "Капсульный образ сезона из базовых вещей DZ.",
        "brand": "DZ", "category": "clothes", "subcategory": "outerwear",
        "shop_id": SHOP_ID, "shop_name": SHOP_NAME, "shop_slug": SHOP_SLUG,
        "price": 8990, "previous_price": None,
        "photo": f"{ASSET_PREFIX}/products/hero-fashion.jpg",
        "photos": [f"{ASSET_PREFIX}/products/hero-fashion.jpg"],
        "sizes": ["S", "M"], "colors": "бежевый",
        "status": "active", "in_stock": True,
        "sellers": _seller_ref(),
        "variants": _variants(["S", "M"], ["бежевый"], 8990),
    },
]

SHOP = {
    "id": SHOP_ID, "slug": SHOP_SLUG, "name": SHOP_NAME, "shop_name": SHOP_NAME,
    "description": "Демо-магазин для визуальной проверки интерфейса DZ.",
    "logo": f"{ASSET_PREFIX}/categories/clothes.jpg",
    "is_active": True, "active": True, "rating": 4.9, "products_count": len(PRODUCTS),
}

SELLER_PROFILE = {
    "seller": {
        "id": SHOP_ID, "shop_name": SHOP_NAME, "shop_slug": SHOP_SLUG,
        "status": "active", "plan": "free_preview", "is_active": True,
    },
    "stats": {"products": len(PRODUCTS), "orders": 0, "returns": 0},
}

SELLER_PRODUCTS = {
    "items": copy.deepcopy(PRODUCTS),
    "total": len(PRODUCTS),
}

SELLER_ORDERS = {"items": [], "total": 0}

SELLER_ANALYTICS = {
    "period": "7d",
    "views": 0, "orders": 0, "revenue": 0,
    "conversion": 0,
}

def category_registry_rows() -> list[dict]:
    rows = []
    for index, category in enumerate(CATEGORIES):
        rows.append({
            "code": category["code"],
            "title": category["name"],
            "summary": "",
            "image_url": category["image_url"],
            "position": category.get("sort", index + 1),
            "is_featured": True,
            "product_type": "generic",
            "available_product_count": sum(
                1 for product in PRODUCTS if product.get("category") == category["code"]
            ),
            "version": 1,
            "subcategories": [
                {
                    "title": sub["name"],
                    "position": sub.get("sort", sub_index + 1),
                    "available_product_count": 0,
                }
                for sub_index, sub in enumerate(category.get("subcategories", []))
            ],
        })
    return rows


TAXONOMY = {
    "categories": [
        {"id": c["id"], "code": c["code"], "name": c["name"], "sort": c["sort"],
         "subcategories": c["subcategories"]}
        for c in CATEGORIES
    ]
}

FAVORITES = {"items": [], "total": 0}

PRODUCT_MEDIA_POLICY = {
    "max_images": 8, "max_video": 1,
    "allowed_image_types": ["image/jpeg", "image/png", "image/webp"],
}

SUBSCRIPTION_STATUS = {
    "status": "active", "plan": "free_preview", "paid_until": None,
    "free_mode": True,
}

PRODUCT_MEDIA = {
    "images": [
        {"url": f"{ASSET_PREFIX}/products/{name}.jpg", "sort": index}
        for index, name in enumerate(["hoodie", "sneakers", "bag"], start=1)
    ],
    "videos": [],
}


def home_payload() -> dict:
    return {
        "ok": True,
        "banners": copy.deepcopy(BANNERS),
        "categories": copy.deepcopy(CATEGORIES),
        "products": copy.deepcopy(PRODUCTS),
        "shop": copy.deepcopy(SHOP),
        "free_mode": True,
    }


def catalog_payload(category: str | None = None) -> dict:
    products = copy.deepcopy(PRODUCTS)
    if category:
        products = [p for p in products if p["category"] == category]
    return {
        "ok": True,
        "products": products,
        "variants": _flat_variants(),
        "shop": copy.deepcopy(SHOP),
        "total": len(products),
    }


def product_payload(product_id: int) -> dict:
    for product in PRODUCTS:
        if product["id"] == product_id:
            data = copy.deepcopy(product)
            data["media"] = PRODUCT_MEDIA
            return data
    return {}


def order_history_payload() -> dict:
    return {"orders": [], "groups": [], "items": [], "total": 0}


def seller_taxonomy_payload() -> dict:
    return copy.deepcopy(TAXONOMY)
