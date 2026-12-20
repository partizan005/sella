from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding='utf-8')


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


config = read('webapp/js/config.js')
api_client = read('webapp/js/api-client.js')
runtime = read('webapp/js/runtime-stability.js')
composition = read('webapp/js/frontend-composition.js') + '\n' + read('webapp/js/frontend-core-composition.js')
index = read('webapp/index.html')
admin = read('webapp/admin.html')
superadmin = read('webapp/superadmin.html')

# Core ownership must stay narrow after Stage 17.6A.
require('stage16-2g-telegram-ui' not in config, 'config.js must not own presentation loaders')
require("document.createElement('script')" not in config, 'config.js must remain public configuration only')
for asset in ('control-plane-runtime.js', 'seller-workspace-runtime.js', 'seller-workspace-products.js', 'seller-workspace-profile.js', 'seller-workspace-telegram.js'):
    require(asset not in api_client, f'api-client.js must not own feature asset: {asset}')
require('nevo-telegram-only-pending' in api_client, 'Telegram-only shell guard must stay in api-client security boundary')
require("target.searchParams.set('workspace', 'seller')" in api_client, 'legacy admin compatibility redirect must remain')
for asset in (
    'dz-brand-runtime.js',
    'dz-early-launch-tariffs.js',
    'dz-payment-kill-switch.js',
    'stage16-5-seller-size-fit.js',
    'dz-buyer-size-fit.js',
    'dz-buyer-stock-pools.js',
    'dz-buyer-product.js',
):
    require(asset not in runtime, f'runtime-stability.js must not own feature asset: {asset}')
require('window.NEVO_RUNTIME=Object.freeze' in runtime, 'runtime-stability.js must retain the proven NEVO_RUNTIME contract')

# One explicit composition owner preserves all proven feature bundles.
required_assets = (
    'stage16-2g-telegram-ui.css',
    'stage16-2g-telegram-ui.js',
    'control-plane-runtime.js',
    'seller-workspace-runtime.js',
    'seller-workspace-products.js',
    'seller-workspace-profile.js',
    'seller-workspace-telegram.js',
    'seller-workspace-polish.js',
    'seller-navigation-stability.js',
    'dz-brand-runtime.js',
    'dz-early-launch-tariffs.js',
    'dz-payment-kill-switch.js',
    'dz-seller-size-fit.css',
    'stage16-5-seller-size-fit.js',
    'stage16-5-editor-dirty-guard.js',
    'stage16-5-2-editor-canonical.js',
    'dz-buyer-size-fit.css',
    'dz-buyer-size-fit.js',
    'dz-buyer-stock-pools.css',
    'dz-buyer-stock-pools.js',
    'dz-buyer-product.css',
    'dz-buyer-product.js',
)
for asset in required_assets:
    require(asset in composition, f'composition owner missing asset: {asset}')

for retired in ('stage16-5-size-fit.css', 'stage16-5-buyer-size-fit.js', 'stage16-5-5-buyer-variant-ux.css'):
    require(retired not in composition, f'retired buyer ownership returned: {retired}')

require(re.search(r"const BUILD = '[A-Za-z0-9._-]+';", composition) is not None, 'composition build marker missing')
require("const isMarketplace" in composition and "const isAdmin" in composition and "const isSuperadmin" in composition, 'composition path scopes missing')
require('if (!isMarketplace && !isSuperadmin) return;' in composition, 'Control Plane path scope changed')
require('if (!isMarketplace) return;' in composition, 'marketplace-only feature scope missing')
require('if (isAdmin || isSuperadmin) return;' in composition, 'seller compatibility admin/superadmin exclusion missing')
require('loadSellerPolish' in composition and 'loadSellerNavigationStability' in composition, 'seller load dependency chain missing')
require("window.NEVO_SELLER_TELEGRAM" in composition, 'seller native readiness branch missing')

# Composition must remain loader-only.
for forbidden in ('apiJson(', 'apiFetch(', 'createClient(', '.from(', '.rpc(', 'service_role', 'sb_secret_', 'new MutationObserver', 'setInterval('):
    require(forbidden not in composition, f'composition must not own data/business/runtime polling: {forbidden}')

for name, html in (('index', index), ('admin', admin), ('superadmin', superadmin)):
    require(html.count('frontend-composition.js') == 1, f'{name} must include frontend composition exactly once')
    require(html.index('runtime-stability.js') < html.index('frontend-composition.js'), f'{name} composition must load after runtime-stability')

print('STAGE17_6_FRONTEND_COMPOSITION_OK')
