from __future__ import annotations

import asyncio

from bot.fastapi_workers import FastAPIBackgroundWorkers


class _Result:
    def __init__(self, data):
        self.data = data


class _RPC:
    def __init__(self, calls, name, payload):
        self.calls = calls
        self.name = name
        self.payload = payload

    def execute(self):
        self.calls.append((self.name, self.payload))
        if self.name == "nevo_release_expired_reservations":
            return _Result({"released_count": 2})
        if self.name == "nevo_cleanup_rate_limits":
            return _Result(3)
        if self.name == "nevo_cleanup_online_users":
            return _Result(4)
        raise AssertionError(self.name)


class _Client:
    def __init__(self, calls):
        self.calls = calls

    def rpc(self, name, payload):
        return _RPC(self.calls, name, payload)


def _config():
    return {
        "reservation_sweep_seconds": 3600,
        "rate_limit_cleanup_seconds": 3600,
        "rate_limit_retention_hours": 48,
        "online_cleanup_seconds": 3600,
        "online_retention_seconds": 86400,
    }


def test_fastapi_background_workers_preserve_authoritative_rpcs():
    calls = []
    manager = FastAPIBackgroundWorkers(
        client_factory=lambda: _Client(calls),
        config=_config(),
    )

    async def run_once():
        await manager.start()
        assert manager.running is True
        assert manager.task_names == (
            "online_presence_cleanup",
            "rate_limit_cleanup",
            "reservation_expiry",
        )
        # All three legacy workers execute one sweep immediately, then sleep.
        for _ in range(100):
            if len(calls) >= 3:
                break
            await asyncio.sleep(0.001)
        await manager.stop()
        assert manager.running is False

    asyncio.run(run_once())

    names = {name for name, _ in calls}
    assert names == {
        "nevo_release_expired_reservations",
        "nevo_cleanup_rate_limits",
        "nevo_cleanup_online_users",
    }
    payloads = {name: payload for name, payload in calls}
    assert payloads["nevo_release_expired_reservations"] == {"p_limit": 100}
    assert payloads["nevo_cleanup_rate_limits"] == {"p_max_age_hours": 48}
    assert payloads["nevo_cleanup_online_users"] == {
        "p_retention_seconds": 86400
    }


def test_fastapi_lifespan_mounts_and_stops_workers_only_when_enabled():
    from fastapi.testclient import TestClient
    from bot.fastapi_server import create_app

    calls = []
    app = create_app(
        runtime_lifecycle_enabled=True,
        worker_client_factory=lambda: _Client(calls),
        worker_config=_config(),
        initialize_observability=False,
    )

    with TestClient(app) as client:
        response = client.get("/health/live")
        assert response.status_code == 200
        manager = app.state.dz_background_workers
        assert manager is not None
        assert manager.running is True
        assert app.state.dz_runtime_lifecycle_enabled is True

    assert manager.running is False
