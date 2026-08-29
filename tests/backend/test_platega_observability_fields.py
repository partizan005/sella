from bot.observability import build_log_record


def test_platega_reconciliation_summary_counts_are_safe_log_fields():
    record = build_log_record(
        "payments.platega.startup_probe.completed",
        stale_before=2,
        stale_after=0,
        seen=2,
        provider_pending=0,
        finalized=2,
        errors=0,
        provider_check_disabled=False,
    )

    assert record["stale_before"] == 2
    assert record["stale_after"] == 0
    assert record["seen"] == 2
    assert record["provider_pending"] == 0
    assert record["finalized"] == 2
    assert record["errors"] == 0
    assert record["provider_check_disabled"] is False
