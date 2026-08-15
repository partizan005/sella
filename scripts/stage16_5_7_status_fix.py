from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

api_path = ROOT / 'bot/api.py'
api = api_path.read_text(encoding='utf-8')
old = '''                        provider_code = str(
                            provider_error.get("code")
                            or provider_error.get("status")
                            or "unknown"
                        )[:80]
'''
new = '''                        provider_code = str(
                            provider_error.get("status")
                            or provider_error.get("code")
                            or "unknown"
                        )[:80]
'''
if api.count(old) != 1:
    raise SystemExit(f'PATCH_GUARD api provider_code: {api.count(old)}')
api_path.write_text(api.replace(old, new, 1), encoding='utf-8')

reg_path = ROOT / 'scripts/stage16_5_7_gemini_interactions_regression_check.py'
reg = reg_path.read_text(encoding='utf-8')
anchor = "need('AI_PROVIDER_INVALID_REQUEST' in api and 'provider_code' in api, 'invalid request diagnostics')\n"
addition = anchor + "need('provider_error.get(\"status\")\\n                            or provider_error.get(\"code\")' in api, 'semantic provider status must precede numeric code')\n"
if reg.count(anchor) != 1:
    raise SystemExit('PATCH_GUARD regression provider order')
reg_path.write_text(reg.replace(anchor, addition, 1), encoding='utf-8')

report_path = ROOT / 'STAGE16_5_7_REPORT.md'
report = report_path.read_text(encoding='utf-8')
needle = '- Adds explicit `FAILED_PRECONDITION` mapping so billing/region failures are no longer hidden behind a generic provider error.\n'
replacement = needle + '- Reads Google semantic error `status` before numeric HTTP-style `code`, so `FAILED_PRECONDITION` is actually detectable.\n'
if report.count(needle) != 1:
    raise SystemExit('PATCH_GUARD report provider status')
report_path.write_text(report.replace(needle, replacement, 1), encoding='utf-8')

print('STAGE16_5_7_PROVIDER_STATUS_OK')
