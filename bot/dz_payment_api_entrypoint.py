"""Candidate DZ API entrypoint with Platega checkout and callback wiring.

This file is not referenced by the canonical runtime entrypoint during P3.4.
Switching production to it is an explicit release-gate action for P3.5.
"""

from __future__ import annotations

import asyncio

import api_server
from dz_payment_api_routes import register_dz_payment_api, validate_payment_api_runtime_config
from platega_webhook import register_platega_webhook


def configure_payment_runtime() -> None:
    validate_payment_api_runtime_config()
    register_dz_payment_api(api_server.app, supabase=api_server.supabase)
    register_platega_webhook(api_server.app, supabase=api_server.supabase)


if __name__ == "__main__":
    configure_payment_runtime()
    asyncio.run(api_server.run_api())
