from bot.seller_pilot_onboarding import build_seller_activation_summary
from bot.seller_registration_policy import (
    seller_description_is_meaningful,
    seller_shop_name_is_meaningful,
)


def seller(**updates):
    row = {
        "shop_name": "Gencore", "description": "Спортивная одежда для тренировок",
        "logo": "https://example.com/logo.png", "phone": "+79990000000",
        "delivery_info": "Доставка по городу", "return_policy": "Обмен и возврат товара в течение 14 дней",
    }
    row.update(updates)
    return row


def product(**updates):
    row = {
        "id": 42, "price": 2500, "photo": "https://example.com/photo.jpg",
        "stock": 3, "variant_inventory_status": "ready",
        "extra_fields": {"is_published": True},
    }
    row.update(updates)
    return row


def summary(seller_row=None, products=None, variants=None, **kwargs):
    return build_seller_activation_summary(
        seller_row if seller_row is not None else seller(),
        products if products is not None else [product()], [],
        variants=variants if variants is not None else [], **kwargs,
    )


def task(result, key):
    return next(item for item in result["tasks"] if item["key"] == key)


def test_invalid_legacy_logo_blocks_identity_and_routes_to_profile():
    result = summary(seller(logo="да"))
    assert task(result, "identity")["done"] is False
    assert result["next_action"]["view"] == "profile"
    assert result["next_blocker"]["code"] == "logo"
    assert result["launch_complete"] is False


def test_meaningful_identity_with_https_logo_is_complete():
    result = summary()
    assert task(result, "identity")["done"] is True
    assert result["launch_complete"] is True


def test_short_real_shop_name_is_allowed():
    result = summary(seller(shop_name="DZ"))
    assert task(result, "identity")["done"] is True


def test_placeholder_shop_name_is_not_meaningful():
    result = summary(seller(shop_name="тест"))
    assert result["next_blocker"]["code"] == "shop_name"


def test_short_placeholder_description_and_returns_are_not_complete():
    result = summary(seller(description="да", return_policy="ок"))
    assert task(result, "identity")["done"] is False
    assert task(result, "returns")["done"] is False
    assert {entry["code"] for entry in result["blockers"]} >= {"description", "return_policy"}


def test_published_needs_setup_blocks_even_with_another_valid_product():
    result = summary(products=[product(), product(id=43, variant_inventory_status="needs_setup")])
    assert task(result, "catalog")["done"] is False
    assert result["counts"]["blocking_products"] == 1
    assert result["counts"]["purchase_ready_products"] == 1
    assert result["next_action"]["view"] == "products"
    assert result["next_blocker"]["code"] == "variant_setup"


def test_hidden_broken_product_does_not_block_valid_published_product():
    result = summary(products=[product(), product(id=43, variant_inventory_status="needs_setup", extra_fields={"is_published": False})])
    assert task(result, "catalog")["done"] is True
    assert result["counts"]["blocking_products"] == 0


def test_variant_product_requires_purchasable_exact_sku():
    variant_product = product(sizes="M,L", stock=99)
    result = summary(products=[variant_product], variants=[{"product_id": 42, "size": "M", "stock": 0, "is_unassigned": False}])
    assert task(result, "catalog")["done"] is False
    assert result["next_blocker"]["code"] == "exact_sku"
    result = summary(products=[variant_product], variants=[{"product_id": 42, "size": "M", "stock": 2, "is_unassigned": False}])
    assert task(result, "catalog")["done"] is True


def test_price_media_and_unassigned_stock_cannot_make_catalog_ready():
    for changes, expected in [
        ({"price": 0}, "price"),
        ({"price": 1.5}, "price"),
        ({"photo": "", "photos": []}, "media"),
    ]:
        result = summary(products=[product(**changes)])
        assert result["next_blocker"]["code"] == expected
    result = summary(products=[product(colors="Синий")], variants=[{"product_id": 42, "color": "Синий", "stock": 5, "is_unassigned": True}])
    assert result["next_blocker"]["code"] == "exact_sku"


def test_pilot10_grant_is_independent_of_launch_readiness():
    event = {"action": "seller.change_plan", "outcome": "success", "metadata": {"grant_reason": "pilot10"}}
    result = summary(seller(logo="да"), pilot10_event=event, founding_number=1)
    assert result["founding_seller"] is True
    assert result["launch_complete"] is False



def test_registration_policy_matches_readiness_identity_gate():
    assert seller_shop_name_is_meaningful("DZ Store") is True
    assert seller_shop_name_is_meaningful("тест") is False
    assert seller_description_is_meaningful(
        "Одежда для города и повседневной жизни"
    ) is True
    assert seller_description_is_meaningful("одежда") is False
