from pathlib import Path

path = Path(__file__).resolve().parents[1] / "bot/api.py"
text = path.read_text(encoding="utf-8")
old = 'API_VERSION = "3C.20.8"'
new = 'API_VERSION = "3C.20.7"'
if text.count(old) != 1:
    raise SystemExit(f"expected one {old!r}, found {text.count(old)}")
path.write_text(text.replace(old, new, 1), encoding="utf-8")
print("STAGE17_2_API_MARKER_OK")
