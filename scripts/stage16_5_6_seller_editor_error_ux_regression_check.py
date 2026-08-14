from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def text(path): return (ROOT / path).read_text(encoding='utf-8')
def need(value, message):
    if not value: raise SystemExit('STAGE16_5_6_REGRESSION: ' + message)

api = text('bot/api.py')
products = text('webapp/js/seller-workspace-products.js')
css = text('webapp/css/stage16-5-2-editor-canonical.css')
sql = text('sql/stage16_5_6_terminal_order_variant_guard_repair.sql')

need('API_VERSION = "3C.20.5"' in api, 'API version')
need('supported_gemini_models' in api and 'gemini-3.6-flash' in api and 'gemini-3.5-flash' in api, 'Gemini model guard')
need('"thinkingConfig"' not in api[api.find('gemini_model ='):api.find('text, finish_reason = extract_candidate_text', api.find('gemini_model ='))], 'AI description still sends thinking config')
need('AI_PROVIDER_IMAGE_REJECTED' in api and 'AI_PROVIDER_BAD_REQUEST' in api and 'provider_code' in api, 'AI provider error mapping')
need('ACTIVE_VARIANT_RESERVATION' in api, 'reserve error code')
need('sectionTone' in products and 'clearSectionNotice' in products, 'section-local notices')
need("sectionTone(editorFields.mediaSection" in products, 'AI feedback is not local to media')
need("error.code === 'ACTIVE_VARIANT_RESERVATION'" in products and 'editorFields.inventorySection' in products, 'reserve feedback is not local to inventory')
need('Этот размер или цвет используется в активном заказе. Завершите или отмените заказ' in products, 'reserve guidance')
need('.swp-section-notice' in css and 'data-tone="warning"' in css and 'data-tone="error"' in css, 'section notice styles')
need('color-mix(in srgb, var(--dzv-text) 18%, transparent)' in css, 'stronger grouped divider')
need('font-weight: 600 !important' in css and 'font-weight: 500 !important' in css, 'row typography clarity')
need("nevo_order_status_code(o.status) not in ('done', 'cancelled')" in sql, 'terminal order guard filter')
need("inventory_state = 'confirmed'" in sql and "nevo_order_status_code(status) = 'done'" in sql, 'stale completed-order cleanup')
need('service_role' not in products.lower(), 'frontend privileged credential')
need('new MutationObserver' not in products, 'frontend MutationObserver patching')
print('STAGE16_5_6_SELLER_EDITOR_ERROR_UX_OK')
