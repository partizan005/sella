"""Delete-product authority for DZ FastAPI."""

from __future__ import annotations

from bot.audit_log_service import append_audit_event_sync
from bot.dz_db_contract import DB_ERROR_PREFIX
from bot.fastapi_read_service import resolve_seller_for_user_sync
from bot.fastapi_product_mutation_common import (
    ProductDeleteResult, ProductMutationError, _actor_role, _audit_unavailable,
)
from bot.product_color_media import iter_color_media_urls


def delete_product_sync(
    client,
    telegram_id: str,
    requested_seller_id,
    product_id,
    client_address: str | None,
) -> ProductDeleteResult:
    seller, _ = resolve_seller_for_user_sync(client, telegram_id, requested_seller_id)
    if not seller:
        raise ProductMutationError(403, "Seller not found")
    seller_id = seller["id"]
    if not product_id:
        raise ProductMutationError(400, "Missing id")

    check = (
        client.table("products")
        .select("id,photo,photos,video_url,color_media")
        .eq("id", product_id)
        .eq("seller_id", seller_id)
        .execute()
    )
    if not check.data:
        raise ProductMutationError(403, "Not found or not yours")
    product = check.data[0]
    media_urls: list[str] = []
    if product.get("photo"):
        media_urls.append(str(product["photo"]))
    if isinstance(product.get("photos"), list):
        media_urls.extend(str(url) for url in product["photos"] if url)
    media_urls.extend(iter_color_media_urls(product.get("color_media")))
    if product.get("video_url"):
        media_urls.append(str(product["video_url"]))
    media_urls = list(dict.fromkeys(media_urls))

    audit_request_id = append_audit_event_sync(
        client,
        actor_telegram_id=telegram_id,
        actor_role=_actor_role(telegram_id),
        seller_id=seller_id,
        action="product.delete",
        entity_type="product",
        entity_id=product_id,
        outcome="requested",
        metadata={"media_count": len(media_urls)},
        client_address=client_address,
        required=True,
    )
    if not audit_request_id:
        _audit_unavailable()

    try:
        (
            client.table("products")
            .delete()
            .eq("id", product_id)
            .eq("seller_id", seller_id)
            .execute()
        )
    except Exception as delete_error:
        if f"{DB_ERROR_PREFIX}PRODUCT_HAS_ACTIVE_RESERVATION" in str(delete_error):
            raise ProductMutationError(
                409,
                "Нельзя удалить товар, пока по нему есть активный заказ",
                code="ACTIVE_PRODUCT_RESERVATION",
            ) from delete_error
        raise

    return ProductDeleteResult(
        product_id=str(product_id),
        seller_id=str(seller_id),
        media_urls=tuple(media_urls),
        audit_request_id=audit_request_id,
        actor_telegram_id=str(telegram_id),
    )


def finalize_delete_audit_sync(
    client,
    result: ProductDeleteResult,
    cleanup_failed: int,
    client_address: str | None,
) -> None:
    append_audit_event_sync(
        client,
        actor_telegram_id=result.actor_telegram_id,
        actor_role=_actor_role(result.actor_telegram_id),
        seller_id=result.seller_id,
        action="product.delete",
        entity_type="product",
        entity_id=result.product_id,
        outcome="success",
        request_id=result.audit_request_id,
        metadata={"media_cleanup_failed": int(cleanup_failed)},
        client_address=client_address,
        required=False,
    )