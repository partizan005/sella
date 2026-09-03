"""FastAPI HTTP adapters for authoritative DZ seller media mutations."""

from __future__ import annotations

import asyncio
from typing import Any, Callable

from fastapi import FastAPI, Request

from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_http_policy import client_ip
from bot.fastapi_media_inspection import (
    MEDIA_KINDS,
    MEDIA_REQUEST_OVERHEAD_BYTES,
    inspect_uploaded_media,
)
from bot.fastapi_media_service import (
    MediaMutationError,
    build_media_object_path,
    finalize_media_delete_sync,
    prepare_media_delete_sync,
    prepare_media_upload_sync,
    register_media_asset_sync,
    remove_storage_object,
    resolve_media_seller_sync,
    storage_public_url,
    upload_storage_object,
)
from bot.fastapi_rate_limit import FastAPIRateLimiter
from bot.fastapi_read_service import run_with_client_sync
from bot.fastapi_runtime_config import API_VERSION
from bot.fastapi_safe_reads import (
    _invalid_json_response,
    _limited,
    _read_json_object,
    _response,
)
from bot.fastapi_security import parse_and_verify_init_data


from bot.fastapi_media_multipart import MultipartUploadError, _read_single_multipart_file


def _service_error_response(error: MediaMutationError | MultipartUploadError):
    payload: dict[str, Any] = {"ok": False, "error": error.message}
    if error.code:
        payload["code"] = error.code
    return _response(payload, status=error.status)


def register_fastapi_media_mutations(
    app: FastAPI,
    *,
    supabase_client: Any | None = None,
    client_factory: Callable[[], Any] = create_server_supabase_client,
    rate_limiter: FastAPIRateLimiter | None = None,
) -> None:
    limiter = rate_limiter or FastAPIRateLimiter(
        supabase_client=supabase_client,
        client_factory=client_factory,
    )

    async def run_sync(operation, *args):
        return await asyncio.to_thread(
            run_with_client_sync,
            operation,
            supabase_client,
            client_factory,
            *args,
        )

    async def authorize_media_seller(
        telegram_id: str,
        seller_hint,
        *,
        kind: str | None = None,
    ):
        try:
            seller = await run_sync(resolve_media_seller_sync, telegram_id, seller_hint)
        except Exception as error:
            print(f"[fastapi_media_authority] error: {type(error).__name__}", flush=True)
            return None, _response({"ok": False, "error": "Internal error"}, status=500)
        if not seller:
            return None, _response({"ok": False, "error": "Seller not found"}, status=404)
        if kind and kind != "shop_logo" and seller.get("status") != "active":
            return seller, _response({"ok": False, "error": "Seller not active"}, status=403)
        return seller, None

    @app.post("/media/upload", include_in_schema=False)
    async def media_upload(request: Request):
        spool = None
        uploaded: tuple[str, str] | None = None
        kind = str(request.headers.get("X-Media-Kind") or "").strip()
        config = MEDIA_KINDS.get(kind)
        if not config:
            return _response({"ok": False, "error": "Invalid media kind"}, status=400)

        init_data = request.headers.get("X-Telegram-Init-Data", "")
        telegram_id, auth_error = parse_and_verify_init_data(init_data)
        if auth_error or not telegram_id:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        telegram_id = str(telegram_id)
        seller, denied = await authorize_media_seller(
            telegram_id,
            request.headers.get("X-Seller-Id"),
            kind=kind,
        )
        if denied:
            return denied
        if kind == "product_video":
            return _response(
                {
                    "ok": False,
                    "error": "Загрузка видео для товаров временно отключена.",
                    "code": "PRODUCT_VIDEO_UPLOAD_DISABLED",
                },
                status=410,
            )

        limited = await _limited(
            limiter,
            f"media-minute:{seller['id']}",
            max_calls=20,
            window=60,
        )
        if limited:
            return limited
        limited = await _limited(
            limiter,
            f"media-hour:{seller['id']}",
            max_calls=120,
            window=3600,
        )
        if limited:
            return limited

        try:
            spool, size_bytes, declared_mime = await _read_single_multipart_file(
                request,
                max_file_bytes=int(config["max_bytes"]),
                max_body_bytes=int(config["max_bytes"]) + MEDIA_REQUEST_OVERHEAD_BYTES,
            )
            if declared_mime != config["mime_type"]:
                return _response(
                    {
                        "ok": False,
                        "error": "Declared file type does not match the selected media kind",
                        "code": "MEDIA_TYPE_MISMATCH",
                    },
                    status=415,
                )
            metadata, validation_error = await asyncio.to_thread(
                inspect_uploaded_media,
                spool,
                size_bytes,
                kind,
            )
            if metadata is None:
                return _response({"ok": False, "error": validation_error}, status=400)

            context = await run_sync(
                prepare_media_upload_sync,
                telegram_id,
                request.headers.get("X-Seller-Id"),
                kind,
                size_bytes,
                metadata,
                client_ip(request),
            )
            bucket, object_path = build_media_object_path(context.seller_id, kind)
            await upload_storage_object(
                bucket,
                object_path,
                spool,
                size_bytes,
                str(config["mime_type"]),
            )
            uploaded = (bucket, object_path)
            try:
                registration = await run_sync(
                    register_media_asset_sync,
                    context,
                    bucket,
                    object_path,
                    size_bytes,
                    metadata,
                    client_ip(request),
                )
            except Exception:
                await remove_storage_object(
                    bucket,
                    object_path,
                    supabase_client=supabase_client,
                    client_factory=client_factory,
                )
                uploaded = None
                raise
            return _response({
                "ok": True,
                "url": storage_public_url(bucket, object_path),
                "asset_id": registration.asset_id,
                "kind": kind,
                "size_bytes": size_bytes,
                "api_version": API_VERSION,
            })
        except (MediaMutationError, MultipartUploadError) as error:
            return _service_error_response(error)
        except Exception as error:
            if uploaded is not None:
                try:
                    await remove_storage_object(
                        uploaded[0],
                        uploaded[1],
                        supabase_client=supabase_client,
                        client_factory=client_factory,
                    )
                except Exception:
                    pass
            print(f"[fastapi_media_upload] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Media upload failed"}, status=500)
        finally:
            if spool is not None:
                spool.close()

    @app.post("/media/delete", include_in_schema=False)
    async def media_delete(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, auth_error = parse_and_verify_init_data(data.get("init_data", ""))
        if auth_error or not telegram_id:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        telegram_id = str(telegram_id)
        seller, denied = await authorize_media_seller(
            telegram_id,
            data.get("seller_id"),
        )
        if denied:
            return denied
        limited = await _limited(
            limiter,
            f"media-delete:{seller['id']}",
            max_calls=30,
            window=60,
        )
        if limited:
            return limited
        try:
            context = await run_sync(
                prepare_media_delete_sync,
                telegram_id,
                data.get("seller_id"),
                data.get("url"),
                client_ip(request),
            )
            await remove_storage_object(
                context.bucket,
                context.object_path,
                supabase_client=supabase_client,
                client_factory=client_factory,
            )
            await run_sync(
                finalize_media_delete_sync,
                context,
                client_ip(request),
            )
            return _response({"ok": True, "api_version": API_VERSION})
        except MediaMutationError as error:
            return _service_error_response(error)
        except Exception as error:
            print(f"[fastapi_media_delete] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Media delete failed"}, status=500)
