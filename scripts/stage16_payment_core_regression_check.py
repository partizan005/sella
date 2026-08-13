from pathlib import Path

root = Path(__file__).resolve().parents[1]
tables = (root / "sql/20260813_stage16_payment_core.sql").read_text(encoding="utf-8").lower()
rpc = (root / "sql/20260813_stage16_payment_core_apply_rpc.sql").read_text(encoding="utf-8").lower()

checks = {
    "orders table": "seller_subscription_orders" in tables,
    "transactions table": "seller_payment_transactions" in tables,
    "orders rls": "seller_subscription_orders enable row level security" in tables,
    "transactions rls": "seller_payment_transactions enable row level security" in tables,
    "provider uniqueness": "seller_payment_transactions_provider_external_uidx" in tables,
    "apply rpc": "dz_apply_subscription_order" in rpc,
    "security invoker": "security invoker" in rpc,
    "row locking": "for update" in rpc,
    "confirmed payment": "status = 'confirmed'" in rpc,
    "amount match": "payment.amount = order_snapshot.price_amount" in rpc,
    "currency match": "payment.currency" in rpc and "order_snapshot.price_currency" in rpc,
    "service role": "service_role" in rpc,
}

failed = [name for name, ok in checks.items() if not ok]
if failed:
    raise SystemExit("PAYMENT_CORE_REGRESSION_FAILED: " + ", ".join(failed))

print("STAGE16_PAYMENT_CORE_REGRESSION_OK")
