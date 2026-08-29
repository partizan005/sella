from bot.observability import build_log_record


def test_platega_reconciliation_summary_uses_existing_safe_status_field():
    summary = (
        "ok=1;before=2;after=0;seen=2;pending=0;"
        "finalized=2;errors=0;disabled=0"
    )
    record = build_log_record(
        "payments.platega.startup_probe.completed",
        status=summary,
        stale_before=2,
        stale_after=0,
        seen=2,
        provider_pending=0,
        finalized=2,
        errors=0,
        provider_check_disabled=False,
    )

    assert record["status"] == summary
    assert "stale_before" not in record
    assert "stale_after" not in record
    assert "seen" not in record
    assert "provider_pending" not in record
    assert "finalized" not in record
    assert "errors" not in record
    assert "provider_check_disabled" not in record
