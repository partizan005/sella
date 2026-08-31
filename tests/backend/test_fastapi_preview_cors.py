from fastapi import FastAPI
from fastapi.testclient import TestClient

from bot.fastapi_http_policy import (
    ALLOWED_HEADERS,
    ALLOWED_METHODS,
    DZFastAPIHTTPPolicyMiddleware,
)
from bot.observability import REQUEST_ID_HEADER


VALID_BRANCH_ORIGIN = (
    "https://sella-git-stage-pdp-ownership-cleanup-"
    "partizan005s-projects.vercel.app"
)
VALID_DEPLOYMENT_ORIGIN = "https://sella-oyb8j1iez-partizan005s-projects.vercel.app"


def build_probe_client() -> TestClient:
    app = FastAPI()
    app.add_middleware(DZFastAPIHTTPPolicyMiddleware)

    @app.get("/probe")
    async def probe():
        return {"ok": True}

    return TestClient(app)


def assert_origin_granted(response, origin: str) -> None:
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert "Origin" in response.headers.get("vary", "")


def test_fastapi_cors_preserves_existing_allowed_origins():
    client = build_probe_client()
    for origin in (
        "https://sella-chi.vercel.app",
        "https://web.telegram.org",
        "null",
    ):
        response = client.get("/probe", headers={"Origin": origin})
        assert_origin_granted(response, origin)


def test_fastapi_cors_accepts_dz_branch_preview_origin():
    response = build_probe_client().get(
        "/probe",
        headers={"Origin": VALID_BRANCH_ORIGIN},
    )
    assert_origin_granted(response, VALID_BRANCH_ORIGIN)


def test_fastapi_cors_accepts_dz_deployment_preview_origin():
    response = build_probe_client().get(
        "/probe",
        headers={"Origin": VALID_DEPLOYMENT_ORIGIN},
    )
    assert_origin_granted(response, VALID_DEPLOYMENT_ORIGIN)


def test_fastapi_cors_rejects_arbitrary_vercel_origin():
    response = build_probe_client().get(
        "/probe",
        headers={"Origin": "https://random-project.vercel.app"},
    )
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers
    assert "Origin" in response.headers.get("vary", "")


def test_fastapi_cors_rejects_lookalike_suffix_origin():
    response = build_probe_client().get(
        "/probe",
        headers={
            "Origin": (
                "https://sella-git-stage-x-partizan005s-projects.vercel.app."
                "evil.example"
            )
        },
    )
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers
    assert "Origin" in response.headers.get("vary", "")


def test_fastapi_cors_rejects_unknown_external_origin():
    response = build_probe_client().get(
        "/probe",
        headers={"Origin": "https://example.com"},
    )
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers
    assert "Origin" in response.headers.get("vary", "")


def test_fastapi_cors_preserves_transport_headers():
    response = build_probe_client().get(
        "/probe",
        headers={"Origin": VALID_BRANCH_ORIGIN},
    )
    assert response.headers["access-control-allow-methods"] == ALLOWED_METHODS
    assert response.headers["access-control-allow-headers"] == ALLOWED_HEADERS
    assert response.headers.get(REQUEST_ID_HEADER)
