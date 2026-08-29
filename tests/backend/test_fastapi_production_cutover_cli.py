from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from bot.fastapi_production_cutover_preflight import stale_platega_pending_count_sync


class Query:
    def __init__(self):
        self.filters = []
        self.limit_value = None
    def select(self, *args, **kwargs): return self
    def eq(self, key, value): self.filters.append(("eq", key, value)); return self
    def lte(self, key, value): self.filters.append(("lte", key, value)); return self
    def limit(self, value): self.limit_value = value; return self
    def execute(self): return SimpleNamespace(data=[{"id": 1}, {"id": 2}])


class Client:
    def __init__(self): self.query = Query()
    def table(self, name):
        assert name == "seller_payment_transactions"
        return self.query


def test_stale_platega_pending_reader_is_bounded_and_read_only():
    client = Client()
    count = stale_platega_pending_count_sync(client, cutoff="2026-08-29T00:00:00+00:00")
    assert count == 2
    assert ("eq", "provider", "platega") in client.query.filters
    assert ("eq", "status", "pending") in client.query.filters
    assert ("lte", "created_at", "2026-08-29T00:00:00+00:00") in client.query.filters
    assert client.query.limit_value == 100
