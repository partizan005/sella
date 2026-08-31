from __future__ import annotations

from aiohttp import web


VALID_BRANCH_ORIGIN = (
    "https://sella-git-stage-pdp-ownership-cleanup-"
    "partizan005s-projects.vercel.app"
)
VALID_DEPLOYMENT_ORIGIN = "https://sella-oyb8j1iez-partizan005s-projects.vercel.app"


class _Request:
    def __init__(self, *, origin: str, method: str = "GET"):
        self.headers = {"Origin": origin}
        self.method = method


async def _ok_handler(_request):
    return web.json_response({"ok": True})


def _assert_vary_origin(response) -> None:
    vary = response.headers.get("Vary", "")
    assert any(token.strip().lower() == "origin" for token in vary.split(","))


async def test_aiohttp_cors_preserves_existing_allowed_origins(api_module):
    for origin in (
        "https://sella-chi.vercel.app",
        "https://web.telegram.org",
        "null",
    ):
        response = await api_module.cors_middleware(
            _Request(origin=origin),
            _ok_handler,
        )
        assert response.status == 200
        assert response.headers["Access-Control-Allow-Origin"] == origin
        _assert_vary_origin(response)


async def test_aiohttp_cors_accepts_dz_branch_preview_origin(api_module):
    response = await api_module.cors_middleware(
        _Request(origin=VALID_BRANCH_ORIGIN),
        _ok_handler,
    )
    assert response.status == 200
    assert response.headers["Access-Control-Allow-Origin"] == VALID_BRANCH_ORIGIN
    _assert_vary_origin(response)


async def test_aiohttp_cors_accepts_dz_deployment_preview_origin(api_module):
    response = await api_module.cors_middleware(
        _Request(origin=VALID_DEPLOYMENT_ORIGIN),
        _ok_handler,
    )
    assert response.status == 200
    assert response.headers["Access-Control-Allow-Origin"] == VALID_DEPLOYMENT_ORIGIN
    _assert_vary_origin(response)


async def test_aiohttp_cors_rejects_arbitrary_vercel_origin(api_module):
    response = await api_module.cors_middleware(
        _Request(origin="https://random-project.vercel.app"),
        _ok_handler,
    )
    assert response.status == 200
    assert "Access-Control-Allow-Origin" not in response.headers
    _assert_vary_origin(response)


async def test_aiohttp_cors_rejects_lookalike_suffix_origin(api_module):
    response = await api_module.cors_middleware(
        _Request(
            origin=(
                "https://sella-git-stage-x-partizan005s-projects.vercel.app."
                "evil.example"
            )
        ),
        _ok_handler,
    )
    assert response.status == 200
    assert "Access-Control-Allow-Origin" not in response.headers
    _assert_vary_origin(response)


async def test_aiohttp_cors_rejects_unknown_external_origin(api_module):
    response = await api_module.cors_middleware(
        _Request(origin="https://example.com"),
        _ok_handler,
    )
    assert response.status == 200
    assert "Access-Control-Allow-Origin" not in response.headers
    _assert_vary_origin(response)


async def test_aiohttp_preflight_uses_same_origin_policy(api_module):
    allowed = await api_module.cors_middleware(
        _Request(origin=VALID_BRANCH_ORIGIN, method="OPTIONS"),
        _ok_handler,
    )
    denied = await api_module.cors_middleware(
        _Request(origin="https://example.com", method="OPTIONS"),
        _ok_handler,
    )

    assert allowed.status == 200
    assert allowed.headers["Access-Control-Allow-Origin"] == VALID_BRANCH_ORIGIN
    _assert_vary_origin(allowed)

    assert denied.status == 200
    assert "Access-Control-Allow-Origin" not in denied.headers
    _assert_vary_origin(denied)
