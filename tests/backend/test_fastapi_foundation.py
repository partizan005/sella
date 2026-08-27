from fastapi.testclient import TestClient

from bot.fastapi_server import CANONICAL_ROUTE_TARGET, create_app, resolve_port


def test_fastapi_foundation_is_isolated_and_alive(monkeypatch):
    client = TestClient(create_app())
    response = client.get("/__fastapi/health/live")

    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "service": "dz-api-fastapi-foundation",
        "migration_phase": "foundation",
        "production_authority": False,
        "canonical_route_target": 45,
        "foundation_version": "FAPI.1",
    }
    assert CANONICAL_ROUTE_TARGET == 45
    assert client.get("/send-order").status_code == 404
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_fastapi_foundation_port_validation(monkeypatch):
    monkeypatch.setenv("PORT", "8181")
    assert resolve_port() == 8181

    monkeypatch.setenv("PORT", "0")
    try:
        resolve_port()
    except RuntimeError as error:
        assert "out of range" in str(error)
    else:
        raise AssertionError("PORT=0 must fail closed")
