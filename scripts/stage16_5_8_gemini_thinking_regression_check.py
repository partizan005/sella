from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
api = (ROOT / 'bot/api.py').read_text(encoding='utf-8')


def need(value, message):
    if not value:
        raise SystemExit('STAGE16_5_8_REGRESSION: ' + message)


need('API_VERSION = "3C.20.8"' in api, 'API version')
need('gemini-3.6-flash' in api, 'Gemini 3.6 Flash model')
need('https://generativelanguage.googleapis.com/v1beta/interactions' in api, 'Interactions endpoint')
need('"generation_config"' in api, 'generation config')
need('"thinking_level": "medium"' in api, 'supported Gemini 3.6 thinking level')
need('"thinking_level": "low"' not in api, 'unsupported Gemini 3.6 low thinking level')
need('"max_output_tokens": 800' in api, 'bounded output')
need('"temperature"' not in api[api.find('gemini_model ='):api.find('if len(text) > 1600:', api.find('gemini_model ='))], 'deprecated temperature in Gemini provider block')
need('"x-goog-api-key": api_key' in api, 'backend header auth')
print('STAGE16_5_8_GEMINI_THINKING_OK')

