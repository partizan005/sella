from __future__ import annotations

import asyncio
import threading

from bot.fastapi_rate_limit import FastAPIRateLimiter


class _Result:
    def __init__(self, data):
        self.data = data


class _RPC:
    def __init__(self, owner, name, params):
        self.owner = owner
        self.name = name
        self.params = params

    def execute(self):
        self.owner.execute_thread = threading.get_ident()
        return _Result({"ok": True, "allowed": False, "retry_after": 17})


class _Supabase:
    def __init__(self):
        self.execute_thread = None
        self.calls = []

    def rpc(self, name, params):
        self.calls.append((name, params))
        return _RPC(self, name, params)


def test_distributed_rate_limit_runs_factory_and_rpc_off_event_loop(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_HASH_SECRET", "dz-rate-limit-test-secret")
    supabase = _Supabase()
    factory_threads = []

    def factory():
        factory_threads.append(threading.get_ident())
        return supabase

    async def scenario():
        event_loop_thread = threading.get_ident()
        limiter = FastAPIRateLimiter(client_factory=factory)
        decision = await limiter.check(
            "verify-seller:111", max_calls=60, window=60
        )
        return event_loop_thread, decision

    event_loop_thread, decision = asyncio.run(scenario())
    assert decision.limited is True
    assert decision.retry_after == 17
    assert factory_threads and factory_threads[0] != event_loop_thread
    assert supabase.execute_thread != event_loop_thread
    assert supabase.calls[0][0] == "nevo_consume_rate_limit"
    params = supabase.calls[0][1]
    assert params["p_scope"] == "verify-seller"
    assert params["p_limit"] == 60
    assert params["p_window_seconds"] == 60
    assert len(params["p_subject_hash"]) == 64
