"""FastAPI adapters for authoritative DZ Control Plane mutations."""

from __future__ import annotations

import asyncio
import uuid
from typing import Any, Callable

from fastapi import FastAPI, Request

from bot.fastapi_control_mutation_service import (
    CONTROL_IMAGE_MAX_BYTES,
    ControlMutationError,
    control_media_object_prefix,
    inspect_control_image,
    normalize_control_media_kind,
    prepare_control_media_upload_sync,
    register_control_media_asset_sync,
    save_home_banner_sync,
)
from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_http_policy import client_ip
from bot.home_promo_service import HomePromoError, save_home_promo_sync
from bot.fastapi_media_multipart import MultipartUploadError, _read_single_multipart_file
from bot.fastapi_media_service import remove_storage_object, storage_public_url, upload_storage_object
from bot.fastapi_rate_limit import FastAPIRateLimiter
from bot.fastapi_read_service import ADMIN_CHAT_ID, CONTROL_PLANE_VERSION, run_with_client_sync
from bot.fastapi_runtime_config import API_VERSION
from bot.fastapi_safe_reads import _invalid_json_response, _limited, _read_json_object, _response
from bot.fastapi_security import parse_and_verify_init_data
from bot.store_merchandising_service import (
    StoreMerchandisingError,
    save_store_merchandising_sync,
)

CONTROL_MEDIA_REQUEST_OVERHEAD_BYTES = 512 * 1024


def _control_error(
    error: ControlMutationError | MultipartUploadError | StoreMerchandisingError | HomePromoError,
):
    payload: dict[str, Any] = {
        "ok": False,
        "error": error.message,
        "api_version": API_VERSION,
        "control_plane_version": CONTROL_PLANE_VERSION,
    }
    if getattr(error, "code", None):
        payload["code"] = error.code
    return _response(payload, status=error.status)


def register_fastapi_control_mutations(
    app: FastAPI,
    *,
    supabase_client: Any | None = None,
    client_factory: Callable[[], Any] = create_server_supabase_client,
    rate_limiter: FastAPIRateLimiter | None = None,
    verify_init_data: Callable[..., tuple[Any, Any]] = parse_and_verify_init_data,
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

    async def authorize(init_data: str, *, scope: str):
        telegram_id, error = verify_init_data(init_data)
        if error or str(telegram_id) != str(ADMIN_CHAT_ID):
            return None, _response({
                "ok": False,
                "error": "Forbidden",
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            }, status=403)
        telegram_id = str(telegram_id)
        limited = await _limited(limiter, f"{scope}:{telegram_id}", max_calls=30, window=60)
        return (None, limited) if limited else (telegram_id, None)

    @app.post("/control/home/banners/save", include_in_schema=False)
    async def control_home_save(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, denied = await authorize(data.get("init_data", ""), scope="control-home-write")
        if denied:
            return denied
        try:
            payload = await run_sync(save_home_banner_sync, telegram_id, data, client_ip(request))
            return _response({
                "ok": True,
                **payload,
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            })
        except ControlMutationError as error:
            return _control_error(error)
        except Exception as error:
            print(f"[fastapi_control_home_save] error: {type(error).__name__}", flush=True)
            return _response({
                "ok": False,
                "error": "Banner was not saved",
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            }, status=500)

    @app.post("/control/home/promo/save", include_in_schema=False)
    async def control_home_promo_save(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, denied = await authorize(
            data.get("init_data", ""),
            scope="control-home-promo-write",
        )
        if denied:
            return denied
        try:
            payload = await run_sync(
                save_home_promo_sync,
                telegram_id,
                data,
                client_ip(request),
            )
            return _response({
                "ok": True,
                **payload,
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            })
        except HomePromoError as error:
            return _control_error(error)
        except Exception as error:
            print(f"[fastapi_control_home_promo_save] error: {type(error).__name__}", flush=True)
            return _response({
                "ok": False,
                "error": "Promo settings were not saved",
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            }, status=500)

    @app.post("/control/stores/save", include_in_schema=False)
    async def control_stores_save(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, denied = await authorize(
            data.get("init_data", ""),
            scope="control-stores-write",
        )
        if denied:
            return denied
        try:
            payload = await run_sync(
                save_store_merchandising_sync,
                telegram_id,
                data,
                client_ip(request),
            )
            return _response({
                "ok": True,
                **payload,
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            })
        except StoreMerchandisingError as error:
            return _control_error(error)
        except Exception as error:
            print(f"[fastapi_control_stores_save] error: {type(error).__name__}", flush=True)
            return _response({
                "ok": False,
                "error": "Store settings were not saved",
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            }, status=500)

    @app.post("/control/media/upload", include_in_schema=False)
    async def control_media_upload(request: Request):
        spool = None
        uploaded_path: str | None = None
        telegram_id, denied = await authorize(
            request.headers.get("X-Telegram-Init-Data", ""),
            scope="control-media-upload",
        )
        if denied:
            return denied
        try:
            kind = normalize_control_media_kind(
                request.headers.get("X-Control-Media-Kind", "home_banner")
            )
            spool, size_bytes, declared_mime = await _read_single_multipart_file(
                request,
                max_file_bytes=CONTROL_IMAGE_MAX_BYTES,
                max_body_bytes=CONTROL_IMAGE_MAX_BYTES + CONTROL_MEDIA_REQUEST_OVERHEAD_BYTES,
            )
            if declared_mime not in {"image/jpeg", "image/png"}:
                raise ControlMutationError(415, "Use JPEG or PNG")
            metadata = await asyncio.to_thread(
                inspect_control_image,
                spool,
                size_bytes,
                declared_mime,
                kind,
            )
            context = await run_sync(
                prepare_control_media_upload_sync,
                telegram_id,
                size_bytes,
                metadata,
                client_ip(request),
                kind,
            )
            object_path = (
                f"{control_media_object_prefix(context.kind)}/"
                f"{uuid.uuid4().hex}.{metadata['extension']}"
            )
            await upload_storage_object(
                "products",
                object_path,
                spool,
                size_bytes,
                metadata["mime_type"],
            )
            uploaded_path = object_path
            public_url = storage_public_url("products", object_path)
            try:
                asset = await run_sync(
                    register_control_media_asset_sync,
                    context,
                    object_path,
                    public_url,
                    size_bytes,
                    metadata,
                    client_ip(request),
                )
            except Exception:
                await remove_storage_object(
                    "products",
                    object_path,
                    supabase_client=supabase_client,
                    client_factory=client_factory,
                )
                uploaded_path = None
                raise
            return _response({
                "ok": True,
                "asset_id": str(asset.get("id") or ""),
                "url": public_url,
                "kind": context.kind,
                "width": metadata["width"],
                "height": metadata["height"],
                "size_bytes": size_bytes,
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            })
        except (ControlMutationError, MultipartUploadError) as error:
            return _control_error(error)
        except Exception as error:
            if uploaded_path:
                try:
                    await remove_storage_object(
                        "products",
                        uploaded_path,
                        supabase_client=supabase_client,
                        client_factory=client_factory,
                    )
                except Exception:
                    pass
            print(f"[fastapi_control_media_upload] error: {type(error).__name__}", flush=True)
            return _response({
                "ok": False,
                "error": "Control media upload failed",
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            }, status=500)
        finally:
            if spool is not None:
                spool.close()
