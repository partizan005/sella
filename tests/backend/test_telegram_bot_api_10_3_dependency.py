from pathlib import Path

from packaging.version import Version


ROOT = Path(__file__).resolve().parents[2]
REQUIREMENTS = ROOT / "requirements.txt"


def _pinned_version(package_name: str) -> Version:
    prefix = f"{package_name}=="
    for raw_line in REQUIREMENTS.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line.lower().startswith(prefix.lower()):
            return Version(line.split("==", 1)[1].strip())
    raise AssertionError(f"{package_name} must be pinned in requirements.txt")


def test_aiogram_supports_telegram_bot_api_10_3():
    version = _pinned_version("aiogram")
    assert Version("3.31.0") <= version < Version("4.0.0"), (
        "Telegram Bot API 10.3 support requires aiogram >= 3.31.0 and < 4.0.0"
    )
