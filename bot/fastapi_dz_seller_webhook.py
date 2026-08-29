"""FastAPI transport/lifecycle adapter for the existing DZ Seller aiogram runtime.

Payment business logic remains in the existing seller middleware/services. This
module owns only FastAPI request handling, Telegram webhook registration and the
aiogram startup/shutdown lifecycle. External side effects are fail-closed until
the explicit FastAPI production cutover gate is enabled.
"""

from __future__ import annotations

import asyncio
import secrets
from typing import Any, Callable

from fastapi import FastAPI, Request
from starlette.responses import JSONResponse

from aiogram import Bot
from aiogram.methods import TelegramMethod

from bot.dz_seller_webhook_core import (
    SELLER_TOKEN_ENV,
    WEBHOOK_PATH,
    WEBHOOK_RETRY_SECONDS,
    install_seller_runtime,
    resolve_webhook_config,
    seller_token,
    webhook_enabled,
)
from bot.fastapi_readiness import readiness_state
from bot.observability import capture_exception, log_event


RuntimeLoader = Callable[[], Any]


def _inactive_response(code: str = "FASTAPI_EXTERNAL_LIFECYCLE_INACTIVE") -> JSONResponse:
    return JSONResponse(
        {
            "ok": False,
            "code": code,
        },
        status_code=503,
        headers={"Retry-After": "60"},
    )


class FastAPIDZSellerWebhook:
    """Own one DZ Seller webhook adapter instance for one FastAPI app."""

    def __init__(
        self,
        app: FastAPI,
        *,
        external_lifecycle_enabled: bool,
        runtime_loader: RuntimeLoader | None = None,
    ) -> None:
        self.app = app
        self.external_lifecycle_enabled = bool(external_lifecycle_enabled)
        self.runtime_loader = runtime_loader
        self.runtime_bundle: Any | None = None
        self.registration_task: asyncio.Task[Any] | None = None
        self.update_tasks: set[asyncio.Task[Any]] = set()
        self.webhook_url = ""
        self.webhook_secret = ""
        self.started = False
        self._initialize_readiness_state()

    @property
    def state(self) -> dict[str, Any]:
        return readiness_state(self.app)

    def _initialize_readiness_state(self) -> None:
        enabled = webhook_enabled()
        self.state.update(
            {
                "dz_seller_webhook_enabled": enabled,
                "dz_seller_webhook_configured": False,
                "dz_seller_webhook_ready": False,
                "dz_seller_webhook_status": (
                    "migration_inactive"
                    if enabled and not self.external_lifecycle_enabled
                    else "configuring"
                    if enabled
                    else "disabled"
                ),
                "dz_seller_payment_checkout_enabled": False,
                "dz_seller_payment_checkout_status": (
                    "migration_inactive"
                    if enabled and not self.external_lifecycle_enabled
                    else "configuring"
                    if enabled
                    else "disabled"
                ),
                "dz_seller_platega_checkout_enabled": False,
                "dz_seller_platega_checkout_status": (
                    "migration_inactive"
                    if enabled and not self.external_lifecycle_enabled
                    else "configuring"
                    if enabled
                    else "disabled"
                ),
            }
        )

    async def _clear_disabled_webhook(self) -> None:
        token = seller_token()
        if not token:
            log_event("seller_webhook.disabled", webhook_enabled=False)
            return

        temporary_bot = Bot(token=token)
        try:
            await temporary_bot.delete_webhook(drop_pending_updates=False)
            self.state["dz_seller_webhook_status"] = "disabled"
            log_event(
                "seller_webhook.disabled_and_cleared",
                webhook_enabled=False,
            )
        except asyncio.CancelledError:
            raise
        except Exception as error:
            log_event(
                "seller_webhook.disable_clear_failed",
                level="error",
                error_type=type(error).__name__,
            )
            capture_exception(
                error,
                event="seller_webhook.disable_clear_failed",
            )
        finally:
            await temporary_bot.session.close()

    async def _ensure_webhook(self) -> None:
        if self.runtime_bundle is None:
            return

        seller_runtime = self.runtime_bundle.seller_runtime
        bot = seller_runtime.bot
        dispatcher = seller_runtime.dp
        failure_streak = 0

        while True:
            try:
                await seller_runtime.configure_bot()
                await bot.set_webhook(
                    self.webhook_url,
                    secret_token=self.webhook_secret,
                    allowed_updates=dispatcher.resolve_used_update_types(),
                    drop_pending_updates=False,
                )
                info = await bot.get_webhook_info()
                if str(info.url or "").rstrip("/") != self.webhook_url.rstrip("/"):
                    raise RuntimeError("Telegram webhook URL verification mismatch")

                self.state["dz_seller_webhook_ready"] = True
                self.state["dz_seller_webhook_status"] = "ready"
                log_event(
                    "seller_webhook.ready",
                    path=WEBHOOK_PATH,
                    ready=True,
                    pending_updates=int(info.pending_update_count or 0),
                )
                return
            except asyncio.CancelledError:
                raise
            except Exception as error:
                self.state["dz_seller_webhook_ready"] = False
                self.state["dz_seller_webhook_status"] = "registration_retry"
                failure_streak += 1
                delay = WEBHOOK_RETRY_SECONDS[
                    min(failure_streak, len(WEBHOOK_RETRY_SECONDS)) - 1
                ]
                log_event(
                    "seller_webhook.registration_retry",
                    level="error",
                    error_type=type(error).__name__,
                    failure_streak=failure_streak,
                    retry_in_seconds=delay,
                )
                if failure_streak in {1, 4, 10}:
                    capture_exception(
                        error,
                        event="seller_webhook.registration_retry",
                        failure_streak=failure_streak,
                        retry_in_seconds=delay,
                    )
                await asyncio.sleep(delay)

    def _workflow_data(self) -> dict[str, Any]:
        if self.runtime_bundle is None:
            return {}
        seller_runtime = self.runtime_bundle.seller_runtime
        dispatcher = seller_runtime.dp
        return {
            "app": self.app,
            "dispatcher": dispatcher,
            **dispatcher.workflow_data,
            "bot": seller_runtime.bot,
        }

    async def start(self) -> None:
        if self.started:
            return
        self.started = True

        if not self.external_lifecycle_enabled:
            log_event(
                "seller_webhook.fastapi_shadow_inactive",
                component="telegram_seller_webhook",
                state="migration_safe",
            )
            return

        enabled = webhook_enabled()
        self.state["dz_seller_webhook_enabled"] = enabled
        if not enabled:
            self.state.update(
                {
                    "dz_seller_webhook_configured": False,
                    "dz_seller_webhook_ready": False,
                    "dz_seller_webhook_status": "disabled",
                    "dz_seller_payment_checkout_enabled": False,
                    "dz_seller_payment_checkout_status": "disabled",
                    "dz_seller_platega_checkout_enabled": False,
                    "dz_seller_platega_checkout_status": "disabled",
                }
            )
            await self._clear_disabled_webhook()
            return

        token = seller_token()
        if not token:
            self.state["dz_seller_webhook_status"] = "config_invalid"
            self.state["dz_seller_payment_checkout_status"] = "config_invalid"
            log_event(
                "seller_webhook.config_invalid",
                level="error",
                reason_code="missing_token",
                token_env_name=SELLER_TOKEN_ENV,
            )
            return

        try:
            self.webhook_url, self.webhook_secret = resolve_webhook_config()
        except ValueError as error:
            self.state["dz_seller_webhook_status"] = "config_invalid"
            self.state["dz_seller_payment_checkout_status"] = "config_invalid"
            log_event(
                "seller_webhook.config_invalid",
                level="error",
                error_type=type(error).__name__,
                reason_code="invalid_webhook_configuration",
            )
            await self._clear_disabled_webhook()
            return

        loader_kwargs: dict[str, Any] = {}
        if self.runtime_loader is not None:
            loader_kwargs["runtime_loader"] = self.runtime_loader
        try:
            self.runtime_bundle = install_seller_runtime(**loader_kwargs)
        except Exception as error:
            self.state["dz_seller_webhook_status"] = "config_invalid"
            self.state["dz_seller_payment_checkout_status"] = "error"
            log_event(
                "seller_webhook.runtime_install_failed",
                level="error",
                error_type=type(error).__name__,
            )
            capture_exception(
                error,
                event="seller_webhook.runtime_install_failed",
            )
            return

        self.state.update(
            {
                "dz_seller_webhook_configured": True,
                "dz_seller_webhook_ready": False,
                "dz_seller_webhook_status": "configured",
                "dz_seller_payment_checkout_enabled": (
                    self.runtime_bundle.stars_enabled
                ),
                "dz_seller_payment_checkout_status": (
                    self.runtime_bundle.stars_status
                ),
                "dz_seller_platega_checkout_enabled": (
                    self.runtime_bundle.platega_enabled
                ),
                "dz_seller_platega_checkout_status": (
                    self.runtime_bundle.platega_status
                ),
            }
        )

        seller_runtime = self.runtime_bundle.seller_runtime
        await seller_runtime.dp.emit_startup(**self._workflow_data())

        self.state["dz_seller_webhook_status"] = "registering"
        self.registration_task = asyncio.create_task(
            self._ensure_webhook(),
            name="dz-fastapi-seller-webhook-registration",
        )

        log_event(
            "seller_webhook.enabled",
            path=WEBHOOK_PATH,
            webhook_enabled=True,
            state="fastapi_transport",
        )

    def _update_done(self, task: asyncio.Task[Any]) -> None:
        self.update_tasks.discard(task)
        if task.cancelled():
            return
        try:
            error = task.exception()
        except asyncio.CancelledError:
            return
        if error is not None:
            log_event(
                "seller_webhook.update_failed",
                level="error",
                error_type=type(error).__name__,
            )
            capture_exception(
                error,
                event="seller_webhook.update_failed",
            )

    async def _feed_update(self, update: dict[str, Any]) -> None:
        if self.runtime_bundle is None:
            return
        seller_runtime = self.runtime_bundle.seller_runtime
        result = await seller_runtime.dp.feed_raw_update(
            bot=seller_runtime.bot,
            update=update,
        )
        if isinstance(result, TelegramMethod):
            await seller_runtime.dp.silent_call_request(
                bot=seller_runtime.bot,
                result=result,
            )

    async def handle(self, request: Request) -> JSONResponse:
        if not self.external_lifecycle_enabled:
            return _inactive_response()

        if (
            self.runtime_bundle is None
            or not bool(self.state.get("dz_seller_webhook_configured", False))
        ):
            return _inactive_response("SELLER_WEBHOOK_NOT_READY")

        supplied_secret = request.headers.get(
            "X-Telegram-Bot-Api-Secret-Token",
            "",
        )
        if not secrets.compare_digest(
            str(supplied_secret or ""),
            str(self.webhook_secret or ""),
        ):
            return JSONResponse({"ok": False}, status_code=401)

        try:
            payload = await request.json()
        except Exception:
            return JSONResponse({"ok": False}, status_code=400)
        if not isinstance(payload, dict):
            return JSONResponse({"ok": False}, status_code=400)

        task = asyncio.create_task(
            self._feed_update(payload),
            name="dz-fastapi-seller-webhook-update",
        )
        self.update_tasks.add(task)
        task.add_done_callback(self._update_done)
        return JSONResponse({})

    async def stop(self) -> None:
        if not self.started:
            return
        self.started = False

        if self.registration_task is not None:
            self.registration_task.cancel()
            await asyncio.gather(
                self.registration_task,
                return_exceptions=True,
            )
            self.registration_task = None

        if self.update_tasks:
            tasks = list(self.update_tasks)
            self.update_tasks.clear()
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

        if self.runtime_bundle is not None:
            seller_runtime = self.runtime_bundle.seller_runtime
            try:
                await seller_runtime.dp.emit_shutdown(**self._workflow_data())
            finally:
                await seller_runtime.bot.session.close()
            self.runtime_bundle = None

        self.state["dz_seller_webhook_ready"] = False
        if self.external_lifecycle_enabled and webhook_enabled():
            self.state["dz_seller_webhook_status"] = "stopped"

        log_event(
            "seller_webhook.fastapi_stopped",
            component="telegram_seller_webhook",
            state="stopped",
        )


def register_fastapi_dz_seller_webhook(
    app: FastAPI,
    *,
    external_lifecycle_enabled: bool,
    runtime_loader: RuntimeLoader | None = None,
) -> FastAPIDZSellerWebhook:
    controller = FastAPIDZSellerWebhook(
        app,
        external_lifecycle_enabled=external_lifecycle_enabled,
        runtime_loader=runtime_loader,
    )
    app.state.dz_seller_webhook_controller = controller
    app.add_api_route(
        WEBHOOK_PATH,
        controller.handle,
        methods=["POST"],
        include_in_schema=False,
    )
    return controller
