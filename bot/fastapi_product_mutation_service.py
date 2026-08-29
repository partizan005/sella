"""Public framework-neutral facade for DZ FastAPI seller product mutations."""

from bot.fastapi_product_mutation_common import (
    PRODUCT_LIMITS,
    ProductCreateResult,
    ProductDeleteResult,
    ProductMutationError,
    ProductUpdateResult,
    normalize_variant_inventory,
    product_limit_for_seller,
    resolve_product_write_seller_sync,
    seller_effective_plan,
)
from bot.fastapi_product_create_service import add_product_sync
from bot.fastapi_product_delete_service import (
    delete_product_sync,
    finalize_delete_audit_sync,
)
from bot.fastapi_product_update_service import (
    mark_price_drop_sent_sync,
    update_product_sync,
)

__all__ = [
    "PRODUCT_LIMITS",
    "ProductCreateResult",
    "ProductDeleteResult",
    "ProductMutationError",
    "ProductUpdateResult",
    "add_product_sync",
    "delete_product_sync",
    "finalize_delete_audit_sync",
    "mark_price_drop_sent_sync",
    "normalize_variant_inventory",
    "product_limit_for_seller",
    "resolve_product_write_seller_sync",
    "seller_effective_plan",
    "update_product_sync",
]
