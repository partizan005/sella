import asyncio
from pathlib import Path
from types import SimpleNamespace

from aiogram.types import InlineKeyboardButton

from bot.dz_preview_bot import create_preview_handler, install


ADMIN_CHAT_ID = 8730894327
VALID_SHARE_URL = (
    "https://sella-git-stage-pdp-ownership-cleanup-"
    "partizan005s-projects.vercel.app/?_vercel_share=secret-token"
)


class FakeMessage:
    def __init__(
        self,
        text,
        *,
        actor_id=ADMIN_CHAT_ID,
        chat_id=ADMIN_CHAT_ID,
        chat_type="private",
        forward_origin=None,
        delete_raises=False,
        answer_raises=False,
    ):
        self.text = text
        self.from_user = SimpleNamespace(id=actor_id) if actor_id is not None else None
        self.chat = SimpleNamespace(id=chat_id, type=chat_type)
        self.forward_origin = forward_origin
        self.delete_raises = delete_raises
        self.answer_raises = answer_raises
        self.deleted = False
        self.answers = []

    async def delete(self):
        if self.delete_raises:
            raise RuntimeError("delete unavailable")
        self.deleted = True

    async def answer(self, text, reply_markup=None):
        if self.answer_raises:
            raise RuntimeError("telegram delivery failed secret-token")
        self.answers.append((text, reply_markup))


class FakeMessageObserver:
    def __init__(self):
        self.registrations = []
        self.handlers = []

    def register(self, handler, *filters):
        registration = SimpleNamespace(callback=handler, filters=filters)
        self.registrations.append((handler, filters))
        self.handlers.append(registration)
        return handler


class FakeDispatcher:
    def __init__(self):
        self.message = FakeMessageObserver()


def make_runtime():
    runtime = SimpleNamespace()
    runtime.ADMIN_CHAT_ID = ADMIN_CHAT_ID
    runtime.dp = FakeDispatcher()
    runtime.button_calls = []
    runtime.log_calls = []

    def button_factory(*, text, emoji_key=None, style=None, **kwargs):
        runtime.button_calls.append(
            {
                "text": text,
                "emoji_key": emoji_key,
                "style": style,
                **kwargs,
            }
        )
        return InlineKeyboardButton(text=text, **kwargs)

    def log_event(event, **kwargs):
        runtime.log_calls.append((event, kwargs))

    runtime.nevo_button = button_factory
    runtime.log_event = log_event
    return runtime


def run_handler(message, runtime=None):
    runtime = runtime or make_runtime()
    handler = create_preview_handler(runtime)
    asyncio.run(handler(message))
    return runtime


def assert_safe_failure_log(runtime):
    assert len(runtime.log_calls) == 1
    event, metadata = runtime.log_calls[0]
    assert event == "dz_preview.handler_failed"
    assert metadata == {"level": "warning", "error_type": "RuntimeError"}
    assert "secret-token" not in repr(runtime.log_calls)
    assert VALID_SHARE_URL not in repr(runtime.log_calls)


def test_preview_handler_returns_real_webapp_button_without_echoing_token():
    message = FakeMessage(f"/preview {VALID_SHARE_URL}")
    runtime = run_handler(message)

    assert message.deleted is True
    assert len(message.answers) == 1
    text, markup = message.answers[0]
    assert text == "DZ Preview готов."
    assert "secret-token" not in text
    assert markup.inline_keyboard[0][0].text == "DZ Preview"
    assert markup.inline_keyboard[0][0].web_app.url == VALID_SHARE_URL
    assert runtime.button_calls[0]["emoji_key"] == "open"
    assert runtime.button_calls[0]["style"] == "primary"
    assert runtime.log_calls == []


def test_preview_handler_delete_failure_does_not_break_valid_preview():
    message = FakeMessage(f"/preview {VALID_SHARE_URL}", delete_raises=True)
    runtime = run_handler(message)

    assert message.deleted is False
    assert message.answers[0][0] == "DZ Preview готов."
    assert message.answers[0][1].inline_keyboard[0][0].web_app.url == VALID_SHARE_URL
    assert runtime.log_calls == []


def test_preview_delivery_failure_is_contained_without_logging_share_token():
    message = FakeMessage(f"/preview {VALID_SHARE_URL}", answer_raises=True)
    runtime = run_handler(message)

    assert message.deleted is True
    assert message.answers == []
    assert_safe_failure_log(runtime)


def test_preview_handler_denies_non_admin_without_button():
    message = FakeMessage(f"/preview {VALID_SHARE_URL}", actor_id=1)
    runtime = run_handler(message)

    assert message.deleted is False
    assert message.answers == [("Недоступно.", None)]
    assert runtime.button_calls == []


def test_preview_unauthorized_delivery_failure_is_contained_without_logging_share_token():
    message = FakeMessage(
        f"/preview {VALID_SHARE_URL}",
        actor_id=1,
        answer_raises=True,
    )
    runtime = run_handler(message)

    assert message.deleted is False
    assert message.answers == []
    assert runtime.button_calls == []
    assert_safe_failure_log(runtime)


def test_preview_handler_denies_non_private_chat_without_button():
    message = FakeMessage(f"/preview {VALID_SHARE_URL}", chat_type="group")
    runtime = run_handler(message)

    assert message.answers == [("Недоступно.", None)]
    assert runtime.button_calls == []


def test_preview_handler_denies_forwarded_command_without_button():
    message = FakeMessage(
        f"/preview {VALID_SHARE_URL}",
        forward_origin=SimpleNamespace(type="user"),
    )
    runtime = run_handler(message)

    assert message.answers == [("Недоступно.", None)]
    assert runtime.button_calls == []


def test_preview_handler_rejects_invalid_url_without_echoing_it():
    malicious = "https://sella-git-x-partizan005s-projects.vercel.app.evil.example/?_vercel_share=leak"
    message = FakeMessage(f"/preview {malicious}")
    runtime = run_handler(message)

    assert message.deleted is False
    assert message.answers == [("Недопустимая DZ Preview ссылка.", None)]
    assert "leak" not in message.answers[0][0]
    assert runtime.button_calls == []


def test_preview_handler_reports_usage_for_missing_url():
    message = FakeMessage("/preview")
    runtime = run_handler(message)

    assert message.answers == [("Использование: /preview <Vercel Share URL>", None)]
    assert runtime.button_calls == []


def test_install_registers_command_once_and_promotes_it_ahead_of_legacy_handlers():
    runtime = make_runtime()
    legacy = SimpleNamespace(callback=lambda _message: None, filters=())
    runtime.dp.message.handlers.append(legacy)

    handler = install(runtime)
    install(runtime)

    assert len(runtime.dp.message.registrations) == 1
    registered_handler, filters = runtime.dp.message.registrations[0]
    assert registered_handler is handler
    assert callable(handler)
    assert len(filters) == 1
    assert filters[0].commands == ("preview",)
    assert runtime.dp.message.handlers[0].callback is handler
    assert runtime.dp.message.handlers[1] is legacy


def test_marketplace_entrypoint_installs_preview_gate_before_polling():
    source = Path("bot/dz_bot_entrypoint.py").read_text(encoding="utf-8")

    assert "from dz_preview_bot import install as install_preview_gate" in source
    assert "install_preview_gate(bot_runtime)" in source
    assert source.index("install_preview_gate(bot_runtime)") < source.index(
        "asyncio.run(bot_runtime.main())"
    )
    assert "WEBAPP_BASE_URL" not in source
