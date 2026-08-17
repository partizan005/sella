from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
api = (ROOT / 'bot/api.py').read_text(encoding='utf-8')

def need(value, message):
    if not value:
        raise SystemExit('STAGE16_5_7_REGRESSION: ' + message)

need('API_VERSION = "3C.20.8"' in api, 'API version')
need('https://generativelanguage.googleapis.com/v1beta/interactions' in api, 'Interactions endpoint')
need('models/"\n            f"{gemini_model}:generateContent' not in api, 'legacy generateContent endpoint remains')
need('"model": gemini_model' in api, 'Interactions model field')
need('"type": "text"' in api and '"type": "image"' in api, 'multimodal Interactions input')
need('"mime_type": "image/jpeg"' in api and '"data": img_b64' in api, 'inline image data')
need('"generation_config"' in api and '"thinking_level": "medium"' in api and '"max_output_tokens": 800' in api, 'Interactions generation config')
need('"thinking_level": "low"' not in api, 'unsupported Gemini 3.6 low thinking level remains')
need('"store": False' in api, 'stateless interaction')
need('extract_interaction_text' in api and 'step.get("type") != "model_output"' in api, 'Interactions response parsing')
need('AI_BILLING_REQUIRED' in api and 'AI_PROVIDER_PRECONDITION' in api, 'precondition mapping')
need('AI_PROVIDER_INVALID_REQUEST' in api and 'provider_code' in api, 'invalid request diagnostics')
need('provider_error.get("status")\n                            or provider_error.get("code")' in api, 'semantic provider status must precede numeric code')
need('"x-goog-api-key": api_key' in api, 'header API key auth')
need('urlencode({"key": api_key})' not in api, 'API key must not be in URL')
print('STAGE16_5_7_GEMINI_INTERACTIONS_OK')

