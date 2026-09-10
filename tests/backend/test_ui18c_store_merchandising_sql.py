from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "sql" / "20260910_ui18c_store_merchandising.sql"


def _sql() -> str:
    assert MIGRATION.exists(), "UI18C store merchandising migration is missing"
    return MIGRATION.read_text(encoding="utf-8").lower()


def test_ui18c_store_merchandising_schema_is_server_only_and_exact():
    sql = _sql()
    assert "create table public.store_merchandising" in sql
    assert "seller_id bigint primary key" in sql
    assert "references public.sellers(id) on delete cascade" in sql
    for column in (
        "is_visible boolean not null default true",
        "is_featured boolean not null default false",
        "position integer not null default 1000",
        "version integer not null default 1",
        "created_by_telegram_id text not null",
        "updated_by_telegram_id text not null",
        "created_at timestamptz not null default now()",
        "updated_at timestamptz not null default now()",
    ):
        assert column in sql


def test_ui18c_store_merchandising_constraints_and_rls_match_approved_plan():
    sql = _sql()
    assert "check (position between 0 and 1000000)" in sql
    assert "check (version >= 1)" in sql
    assert "check (not is_featured or is_visible)" in sql
    assert "alter table public.store_merchandising enable row level security" in sql
    assert "create policy" not in sql
