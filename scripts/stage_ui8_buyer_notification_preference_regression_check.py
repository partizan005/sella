from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    target = ROOT / path
    if not target.exists():
        raise AssertionError(f"missing required file: {path}")
    return target.read_text(encoding="utf-8")


def require(text: str, needle: str, message: str) -> None:
    if needle not in text:
        raise AssertionError(message)


def forbid(text: str, needle: str, message: str) -> None:
    if needle in text:
        raise AssertionError(message)


def main() -> None:
    frontend = read("webapp/js/frontend-composition.js")
    marketplace = read("webapp/js/marketplace-app.js")
    index_html = read("webapp/index.html")
    fastapi_mutations = read("bot/fastapi_buyer_mutations.py")

    # Existing server-backed authority must remain the source of truth.
    require(
        marketplace,
        "'/notification-preferences'",
        "buyer notification preference must remain server-backed",
    )
    require(
        marketplace,
        "requestTelegramWriteAccess",
        "enabling notifications must still request Telegram write access",
    )
    require(
        marketplace,
        "profileNotificationPreferenceEnabled = previousPreference",
        "notification toggle must retain rollback on failure",
    )
    require(
        fastapi_mutations,
        '@app.post("/notification-preferences"',
        "FastAPI must remain the notification preference endpoint owner",
    )
    require(
        fastapi_mutations,
        "parse_and_verify_init_data",
        "notification preference endpoint must verify Telegram initData server-side",
    )

    # Stable DOM anchors already exist; UI-8 must expose them rather than duplicate state.
    require(index_html, 'id="profileWriteAccessCard"', "missing notification profile card anchor")
    require(index_html, 'id="profileNotificationToggle"', "missing notification toggle anchor")
    require(index_html, 'id="profileNotificationSwitch"', "missing notification switch anchor")

    # UI-8 presentation must be composed only for the marketplace.
    require(
        frontend,
        "DZ_BUYER_NOTIFICATION_PREFERENCE_BUILD",
        "UI-8 composition build is missing",
    )
    require(
        frontend,
        "./css/dz-buyer-notification-preference.css",
        "UI-8 notification stylesheet is not composed",
    )
    require(
        frontend,
        "./js/dz-buyer-notification-preference.js",
        "UI-8 notification presentation module is not composed",
    )

    module = read("webapp/js/dz-buyer-notification-preference.js")
    style = read("webapp/css/dz-buyer-notification-preference.css")

    require(
        module,
        "row.classList.remove('nevo-ref-runtime-only')",
        "UI-8 must reveal the existing server-backed notification card",
    )
    require(
        module,
        "nevo-ref-notification-card",
        "UI-8 must mount the notification control into canonical profile styling",
    )
    require(
        module,
        "Уведомления о заказах",
        "UI-8 must use the approved user-facing notification title",
    )
    require(
        module,
        "Статусы и изменения заказов",
        "UI-8 must explain the single supported notification preference",
    )
    require(
        module,
        "Обновите Telegram, чтобы управлять уведомлениями",
        "UI-8 must show a visible unsupported-Telegram state",
    )
    require(
        module,
        "aria-describedby",
        "UI-8 switch must expose supporting copy to assistive technology",
    )
    require(
        module,
        "MutationObserver",
        "UI-8 presentation must react to the existing preference state classes",
    )

    # Presentation module must never become a second API/business-logic owner.
    for forbidden in ("apiJson(", "apiFetch(", "fetch(", "/notification-preferences"):
        forbid(
            module,
            forbidden,
            f"UI-8 presentation module must not own network/business logic: {forbidden}",
        )

    require(
        style,
        "#profileWriteAccessCard.nevo-ref-notification-card",
        "UI-8 canonical notification card selector is missing",
    )
    require(
        style,
        ".nevo-ref-notification-switch-track",
        "UI-8 iPhone-style switch track is missing",
    )
    require(
        style,
        "#profileNotificationToggle:checked + .nevo-ref-notification-switch-track",
        "UI-8 checked switch state is missing",
    )
    require(
        style,
        ".is-unsupported",
        "UI-8 unsupported state styling is missing",
    )

    print("UI-8 buyer notification preference contract: OK")


if __name__ == "__main__":
    main()
