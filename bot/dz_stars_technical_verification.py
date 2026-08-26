"""Compatibility hook for the retired 1-Star verification module.

The old owner-only 1-XTR smoke flow is gone. DZ Seller still imports this module
for backward compatibility, so the existing install call is reused to install
the production P3.6 Telegram Stars checkout without editing the large legacy bot
module in-place. No legacy invoice, handler or payment RPC is registered.
"""

from __future__ import annotations

import sys
from typing import Any

from dz_seller_stars_checkout import install_stars_checkout


def install_technical_verification(
    *,
    dp: Any,
    bot: Any,
    supabase: Any,
    seller_lookup: Any,
) -> bool:
    """Install the canonical Stars checkout through the existing import hook."""

    seller_runtime = sys.modules.get("dz_seller_bot")
    if seller_runtime is None:
        return False
    if getattr(seller_runtime, "dp", None) is not dp:
        return False
    if getattr(seller_runtime, "bot", None) is not bot:
        return False
    if getattr(seller_runtime, "supabase", None) is not supabase:
        return False
    if getattr(seller_runtime, "seller_for_telegram_id", None) is not seller_lookup:
        return False
    return install_stars_checkout(seller_runtime=seller_runtime)
