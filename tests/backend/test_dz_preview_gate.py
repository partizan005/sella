import pytest

from bot.dz_preview_gate import (
    PreviewGateError,
    extract_preview_url_from_command,
    is_allowed_dz_preview_origin,
    is_dz_preview_hostname,
    is_preview_command_authorized,
    validate_preview_share_url,
)


VALID_BRANCH_HOST = (
    "sella-git-stage-pdp-ownership-cleanup-"
    "partizan005s-projects.vercel.app"
)
VALID_DEPLOYMENT_HOST = "sella-oyb8j1iez-partizan005s-projects.vercel.app"
VALID_BRANCH_SHARE = f"https://{VALID_BRANCH_HOST}/?_vercel_share=abc123"
VALID_DEPLOYMENT_SHARE = (
    f"https://{VALID_DEPLOYMENT_HOST}/index.html?_vercel_share=abc123"
)
ADMIN_CHAT_ID = 8730894327


@pytest.mark.parametrize("url", [VALID_BRANCH_SHARE, VALID_DEPLOYMENT_SHARE])
def test_validate_preview_share_url_accepts_dz_preview(url):
    assert validate_preview_share_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        f"http://{VALID_BRANCH_HOST}/?_vercel_share=x",
        f"https://user:pass@{VALID_BRANCH_HOST}/?_vercel_share=x",
        f"https://{VALID_BRANCH_HOST}:443/?_vercel_share=x",
        f"https://{VALID_BRANCH_HOST}:444/?_vercel_share=x",
        f"https://{VALID_BRANCH_HOST}/?_vercel_share=x#frag",
        f"https://{VALID_BRANCH_HOST}/",
        f"https://{VALID_BRANCH_HOST}/?_vercel_share=",
        f"https://{VALID_BRANCH_HOST}/?_vercel_share=a&_vercel_share=b",
        "https://sella-chi.vercel.app/?_vercel_share=x",
        "https://sella-partizan005s-projects.vercel.app/?_vercel_share=x",
        "https://sella-git-main-partizan005s-projects.vercel.app/?_vercel_share=x",
        (
            "https://sella-git-main-partizan005s-projects.vercel.app.evil.example/"
            "?_vercel_share=x"
        ),
        "https://other-git-stage-x-partizan005s-projects.vercel.app/?_vercel_share=x",
        "https://sella-git-stage-x-someone-projects.vercel.app/?_vercel_share=x",
    ],
)
def test_validate_preview_share_url_rejects_untrusted_urls(url):
    with pytest.raises(PreviewGateError):
        validate_preview_share_url(url)


def test_validate_preview_share_url_rejects_control_characters():
    with pytest.raises(PreviewGateError):
        validate_preview_share_url(VALID_BRANCH_SHARE + "\n")


def test_validate_preview_share_url_rejects_overlong_input():
    overlong = VALID_BRANCH_SHARE + ("a" * 2100)
    with pytest.raises(PreviewGateError):
        validate_preview_share_url(overlong)


@pytest.mark.parametrize("hostname", [VALID_BRANCH_HOST, VALID_DEPLOYMENT_HOST])
def test_is_dz_preview_hostname_accepts_owned_preview_hosts(hostname):
    assert is_dz_preview_hostname(hostname) is True


@pytest.mark.parametrize(
    "hostname",
    [
        "sella-chi.vercel.app",
        "sella-partizan005s-projects.vercel.app",
        "sella-git-main-partizan005s-projects.vercel.app",
        "evil.vercel.app",
        "sella-git-x-partizan005s-projects.vercel.app.evil.example",
        "other-git-x-partizan005s-projects.vercel.app",
    ],
)
def test_is_dz_preview_hostname_rejects_non_preview_hosts(hostname):
    assert is_dz_preview_hostname(hostname) is False


@pytest.mark.parametrize(
    "origin",
    [
        f"https://{VALID_BRANCH_HOST}",
        f"https://{VALID_DEPLOYMENT_HOST}",
    ],
)
def test_is_allowed_dz_preview_origin_accepts_pure_owned_origins(origin):
    assert is_allowed_dz_preview_origin(origin) is True


@pytest.mark.parametrize(
    "origin",
    [
        f"https://{VALID_BRANCH_HOST}/",
        f"https://{VALID_BRANCH_HOST}/path",
        f"https://{VALID_BRANCH_HOST}?x=1",
        f"https://{VALID_BRANCH_HOST}#fragment",
        "https://random-project.vercel.app",
        "https://sella-git-x-partizan005s-projects.vercel.app.evil.example",
        "http://sella-git-x-partizan005s-projects.vercel.app",
    ],
)
def test_is_allowed_dz_preview_origin_rejects_non_origin_or_unowned_values(origin):
    assert is_allowed_dz_preview_origin(origin) is False


def test_extract_preview_url_from_command_extracts_single_argument():
    assert extract_preview_url_from_command(f"/preview {VALID_BRANCH_SHARE}") == VALID_BRANCH_SHARE
    assert (
        extract_preview_url_from_command(f"/preview@dz_app_bot {VALID_BRANCH_SHARE}")
        == VALID_BRANCH_SHARE
    )


@pytest.mark.parametrize("text", ["", "/preview", "/start", "preview https://example.com"])
def test_extract_preview_url_from_command_rejects_missing_or_other_commands(text):
    assert extract_preview_url_from_command(text) == ""


def test_preview_command_authorization_requires_exact_private_superadmin_context():
    assert is_preview_command_authorized(
        actor_id=ADMIN_CHAT_ID,
        chat_id=ADMIN_CHAT_ID,
        chat_type="private",
        is_forwarded=False,
        admin_chat_id=ADMIN_CHAT_ID,
    ) is True


@pytest.mark.parametrize(
    "overrides",
    [
        {"actor_id": 1},
        {"chat_id": 1},
        {"chat_type": "group"},
        {"chat_type": "channel"},
        {"is_forwarded": True},
    ],
)
def test_preview_command_authorization_fails_closed(overrides):
    kwargs = {
        "actor_id": ADMIN_CHAT_ID,
        "chat_id": ADMIN_CHAT_ID,
        "chat_type": "private",
        "is_forwarded": False,
        "admin_chat_id": ADMIN_CHAT_ID,
    }
    kwargs.update(overrides)
    assert is_preview_command_authorized(**kwargs) is False
