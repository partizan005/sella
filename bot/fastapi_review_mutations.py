"""FastAPI adapters for verified buyer review mutations."""

from __future__ import annotations

import asyncio
from typing import Any, Callable

from fastapi import FastAPI, Request

from bot.fastapi_account_read_service import normalize_relation_id
from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_rate_limit import FastAPIRateLimiter
from bot.fastapi_read_service import run_with_client_sync
from bot.fastapi_review_mutation_service import (
    ReviewMutationServiceError,
    delete_verified_review_sync,
    save_verified_review_sync,
)
from bot.fastapi_runtime_config import API_VERSION
from bot.fastapi_safe_reads import (
    _invalid_json_response,
    _limited,
    _read_json_object,
    _response,
)
from bot.fastapi_security import parse_and_verify_init_data


def _service_error_response(error: ReviewMutationServiceError):
    return _response({"ok": False, "error": error.message}, status=error.status)


def register_fastapi_review_mutations(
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

    @app.post("/submit-review", include_in_schema=False)
    async def submit_review(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()

        buyer_telegram_id, auth_error = parse_and_verify_init_data(
            data.get("init_data", "")
        )
        if auth_error or not buyer_telegram_id:
            return _response({"ok": False, "error": "Auth required"}, status=403)

        limited = await _limited(
            limiter,
            f"review-save:{buyer_telegram_id}",
            max_calls=15,
            window=60,
        )
        if limited:
            return limited

        order_id, order_error = normalize_relation_id(
            data.get("order_id"), "order_id"
        )
        product_id, product_error = normalize_relation_id(
            data.get("product_id"), "product_id"
        )
        if order_error or product_error:
            return _response(
                {"ok": False, "error": "Invalid review target"},
                status=400,
            )

        try:
            stars = int(data.get("stars"))
        except (TypeError, ValueError):
            stars = 0
        if not 1 <= stars <= 5:
            return _response({"ok": False, "error": "Invalid stars"}, status=400)

        comment = str(data.get("comment") or "").strip()[:2000] or None

        try:
            payload = await run_sync(
                save_verified_review_sync,
                str(buyer_telegram_id),
                order_id,
                product_id,
                stars,
                comment,
            )
            return _response({
                "ok": True,
                "review": payload,
                "api_version": API_VERSION,
            })
        except ReviewMutationServiceError as error:
            return _service_error_response(error)
        except Exception as error:
            print(
                f"[fastapi_submit_review] error: {type(error).__name__}",
                flush=True,
            )
            return _response({"ok": False, "error": "Internal error"}, status=500)

    @app.post("/reviews/delete", include_in_schema=False)
    async def delete_review(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()

        buyer_telegram_id, auth_error = parse_and_verify_init_data(
            data.get("init_data", "")
        )
        if auth_error or not buyer_telegram_id:
            return _response({"ok": False, "error": "Auth required"}, status=403)

        limited = await _limited(
            limiter,
            f"review-delete:{buyer_telegram_id}",
            max_calls=10,
            window=60,
        )
        if limited:
            return limited

        review_id, review_error = normalize_relation_id(
            data.get("review_id"), "review_id"
        )
        if review_error:
            return _response({"ok": False, "error": "Invalid review_id"}, status=400)

        try:
            payload = await run_sync(
                delete_verified_review_sync,
                str(buyer_telegram_id),
                review_id,
            )
            return _response({
                "ok": True,
                "review": payload,
                "api_version": API_VERSION,
            })
        except ReviewMutationServiceError as error:
            return _service_error_response(error)
        except Exception as error:
            print(
                f"[fastapi_delete_review] error: {type(error).__name__}",
                flush=True,
            )
            return _response({"ok": False, "error": "Internal error"}, status=500)
