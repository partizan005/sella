from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "bot" / "api.py"

text = API.read_text(encoding="utf-8")

old_version = 'API_VERSION = "3C.20.2"'
new_version = 'API_VERSION = "3C.20.3"'
if text.count(old_version) != 1:
    raise SystemExit(f"expected exactly one API version marker, got {text.count(old_version)}")
text = text.replace(old_version, new_version, 1)

old_config = '''                    "generationConfig": {
                        "temperature": 0.5 if attempt == 0 else 0.35,
                        "maxOutputTokens": 400,
                        "thinkingConfig": {"thinkingBudget": 0},
                    },'''
new_config = '''                    "generationConfig": {
                        "maxOutputTokens": 400,
                        "thinkingConfig": {"thinkingLevel": "low"},
                    },'''
if text.count(old_config) != 1:
    raise SystemExit(f"expected exactly one legacy Gemini config, got {text.count(old_config)}")
text = text.replace(old_config, new_config, 1)

API.write_text(text, encoding="utf-8")
print("STAGE16_5_2_GEMINI_PATCH_OK")
