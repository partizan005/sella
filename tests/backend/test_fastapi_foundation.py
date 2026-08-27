from fastapi.testclient import TestClient

from bot.fastapi_server import CANONICAL_ROUTE_TARGET, create_app, resolve_port


def test_fastapi_first_canonical_liveness_has_aiohttp_parity():
    client = TestClient(create_app())
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_fastapi_migration_app_is_fail_closed_for_unmigrated_routes():
    client = TestClient(create_app())
    response = client.get("/__fastapi/health/live")

    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "service": "dz-api-fastapi-migration",
        "migration_phase": "native-route-migration",
        "production_authority": False,
        "canonical_route_target": 45,
        "native_route_count": 1,
        "foundation_version": "FAPI.2",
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
