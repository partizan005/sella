#!/usr/bin/env python3
"""Static safety gate for DZ Tooling 4.2 targeted Ruff correctness cleanup."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "bot/api.py"
BOT = ROOT / "bot/bot.py"
RUFF_CONFIG = ROOT / "ruff.toml"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"TOOLING_RUFF_CORRECTNESS_REGRESSION: {message}")


api = API.read_text(encoding="utf-8")
bot = BOT.read_text(encoding="utf-8")
ruff_config = RUFF_CONFIG.read_text(encoding="utf-8")

require(
    not re.search(r"(?m)^\s*except\s*:\s*$", api),
    "bare except returned to bot/api.py",
)
require(
    "except (TypeError, ValueError, AssertionError):" in api,
    "price validation must catch only conversion/range validation errors",
)
require(
    api.count("except (TypeError, ValueError):") >= 2,
    "optional numeric product validation must remain narrowly scoped",
)
require(
    'size_stock = existing_product.get("size_stock")' not in api,
    "dead metadata-only size_stock assignment returned",
)
require(
    'text=f"Открыть в DZ"' not in bot,
    "placeholder-free DZ button f-string returned",
)
require(
    'text="Открыть в DZ"' in bot,
    "DZ product-open button label is missing",
)
require(
    "except Exception as e:\n\t\t\tawait message.answer(\"Ошибка открытия товара.\"" not in bot,
    "unused exception binding returned in product-open handler",
)

for marker in (
    'target-version = "py311"',
    'select = ["E4", "E7", "E9", "F"]',
):
    require(marker in ruff_config, f"Tooling 4.1 Ruff baseline config changed: {marker!r}")

print(
    "TOOLING_RUFF_CORRECTNESS_REGRESSION_OK: product numeric validation no longer uses bare "
    "except; targeted dead locals/DZ button f-string cleanup is preserved; Tooling 4.1 baseline "
    "remains unchanged and intentional E402/bootstrap ordering is not rewritten."
)
