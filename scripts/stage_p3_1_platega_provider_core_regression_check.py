"""Static regression gate for Stage P3.1 Platega Provider Core."""

from __future__ import annotations

import ast
import pathlib
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE_PATH = ROOT / "bot" / "platega_provider.py"
SOURCE = SOURCE_PATH.read_text(encoding="utf-8")
TREE = ast.parse(SOURCE, filename=str(SOURCE_PATH))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


compile(SOURCE, str(SOURCE_PATH), "exec")

require(
    'PLATEGA_BASE_URL = "https://app.platega.io"' in SOURCE,
    "Platega base URL must stay on the documented HTTPS endpoint",
)
require(
    'PLATEGA_CREATE_PATH = "/v2/transaction/process"' in SOURCE,
    "P3.1 must use provider-selected payment method endpoint",
)
require(
    'PLATEGA_STATUS_PATH_PREFIX = "/transaction/"' in SOURCE,
    "Server-to-server status lookup endpoint is required",
)
require(
    'PLATEGA_MERCHANT_ENV = "PLATEGA_MERCHANT_ID"' in SOURCE
    and 'PLATEGA_SECRET_ENV = "PLATEGA_SECRET"' in SOURCE,
    "Credentials must come from backend environment variables",
)
require(
    'secret: str = field(repr=False)' in SOURCE,
    "Provider secret must be excluded from configuration repr",
)
require(
    '"X-MerchantId": self._config.merchant_id' in SOURCE
    and '"X-Secret": self._config.secret' in SOURCE,
    "Authenticated Platega headers are required",
)
require(
    '"metadata": _metadata(' in SOURCE and 'result = {"userId": normalized_user_id}' in SOURCE,
    "Payer metadata.userId must be sent for anti-fraud compatibility",
)

builder = next(
    node
    for node in ast.walk(TREE)
    if isinstance(node, ast.FunctionDef) and node.name == "_build_create_payload"
)
builder_source = ast.get_source_segment(SOURCE, builder) or ""
require(
    '"paymentMethod"' not in builder_source,
    "Generic v2 payment creation must not freeze a payment method",
)
require(
    "allow_redirects=False" in SOURCE,
    "Provider API requests must not silently follow redirects",
)
require(
    'parsed.scheme.lower() != "https"' in SOURCE,
    "Return/provider URLs must fail closed unless HTTPS",
)
require(
    "performs exactly one POST attempt" in SOURCE and "blindly retry" in SOURCE,
    "Create-payment no-retry ambiguity contract must remain documented",
)
require(
    "transaction id does not match the requested transaction" in SOURCE,
    "GET verification must reject mismatched transaction ids",
)
require(
    "paymentDetails" in SOURCE and "_normalize_amount" in SOURCE and "_normalize_currency" in SOURCE,
    "Status verification must parse provider amount and currency",
)

for node in ast.walk(TREE):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        require(
            "1cc90ead-a15b-4fbd-b18b-aacea2e03da6" not in node.value,
            "Live merchant id must never be committed",
        )

print("P3.1 PLATEGA PROVIDER CORE REGRESSION: SUCCESS")
sys.exit(0)
