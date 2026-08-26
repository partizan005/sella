"""Retired legacy 1-Star technical verification shim.

Stage P3.6 replaces the owner-only smoke flow with the production Telegram Stars
checkout on the unified seller_subscription_orders / seller_payment_transactions
ledger.  The import is kept temporarily so older DZ Seller code can load safely;
no handlers, invoices or legacy payment RPC calls are registered anymore.
"""

from __future__ import annotations

from typing import Any


def install_technical_verification(
    *,
    dp: Any,
    bot: Any,
    supabase: Any,
    seller_lookup: Any,
) -> bool:
    """Legacy compatibility entry point; intentionally registers nothing."""

    return False
