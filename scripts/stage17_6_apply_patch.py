from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding='utf-8')


def write(path: str, content: str) -> None:
    (ROOT / path).write_text(content, encoding='utf-8')


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f'STAGE17_6_PATCH_FAIL: {label}: expected 1 match, found {count}')
    return text.replace(old, new, 1)


def truncate_from(text: str, marker: str, label: str) -> str:
    count = text.count(marker)
    if count != 1:
        raise SystemExit(f'STAGE17_6_PATCH_FAIL: {label}: expected 1 marker, found {count}')
    return text.split(marker, 1)[0].rstrip() + '\n'


def patch_config() -> None:
    text = read('webapp/js/config.js')
    text = truncate_from(text, '/* Stage 16.2G — Telegram-native UI polish bootstrap.', 'config feature bootstrap')
    write('webapp/js/config.js', text)


def patch_api_client() -> None:
    text = read('webapp/js/api-client.js')
    text = truncate_from(text, '/* Stage 16.1 shared feature bootstrap. */', 'api-client feature bootstrap')
    write('webapp/js/api-client.js', text)


def patch_runtime() -> None:
    text = read('webapp/js/runtime-stability.js')
    for line in (
        "    const DZ_BRAND_BUILD = '16.DZ.0';\n",
        "    const DZ_EARLY_LAUNCH_BUILD = '16.EL.0';\n",
        "    const DZ_PAYMENT_KILL_SWITCH_BUILD = '17.1.0';\n",
        "    const DZ_STAGE16_5_BUILD = '16.5.5';\n",
    ):
        text = replace_once(text, line, '', f'runtime constant {line.strip()}')

    start = '    function loadDzBrandRuntime() {\n'
    end = '    function sleep(ms) {\n'
    if text.count(start) != 1 or text.count(end) != 1:
        raise SystemExit('STAGE17_6_PATCH_FAIL: runtime feature loader block markers changed')
    before, rest = text.split(start, 1)
    _, after = rest.split(end, 1)
    text = before + end + after

    calls = (
        '    loadDzBrandRuntime();\n'
        '    loadDzEarlyLaunchTariffs();\n'
        '    loadDzPaymentKillSwitch();\n'
        '    loadDzStage16_5();\n'
    )
    text = replace_once(text, calls, '', 'runtime feature loader calls')
    write('webapp/js/runtime-stability.js', text)


COMPOSITION = r'''/* Stage 17.6A — explicit frontend feature composition owner.
 * Core modules stay narrow:
 *   config.js             -> public configuration only
 *   api-client.js         -> HTTP + Telegram-only request boundary
 *   runtime-stability.js  -> splash / Telegram lifecycle / runtime state
 *
 * This file owns feature asset composition only. It contains no data authority,
 * business mutations, privileged credentials, DOM observers, or recurring loops.
 */
(function () {
    'use strict';

    const BUILD = '17.6.0';
    const DZ_BRAND_BUILD = '16.DZ.0';
    const DZ_EARLY_LAUNCH_BUILD = '16.EL.0';
    const DZ_PAYMENT_KILL_SWITCH_BUILD = '17.1.0';
    const DZ_STAGE16_5_BUILD = '16.5.5';
    const pathname = String(window.location && window.location.pathname || '').toLowerCase();
    const isMarketplace = pathname === '/' || pathname.endsWith('/index.html');
    const isAdmin = pathname.endsWith('/admin.html');
    const isSuperadmin = pathname.endsWith('/superadmin.html');

    function addStyle(selector, href, dataName, dataValue) {
        if (document.querySelector(selector)) return null;
        const style = document.createElement('link');
        style.rel = 'stylesheet';
        style.href = href;
        if (dataName) style.dataset[dataName] = dataValue;
        document.head.appendChild(style);
        return style;
    }

    function addScript(selector, src, dataName, dataValue, options) {
        const existing = document.querySelector(selector);
        if (existing) return existing;
        const script = document.createElement('script');
        script.src = src;
        script.async = Boolean(options && options.async);
        if (dataName) script.dataset[dataName] = dataValue;
        if (options && options.load) script.addEventListener('load', options.load, { once: true });
        if (options && options.error) script.addEventListener('error', options.error, { once: true });
        document.head.appendChild(script);
        return script;
    }

    function loadStage16_2g() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-nevo-stage16-2g-ui]',
            './css/stage16-2g-telegram-ui.css?v=16.2G.0',
            'nevoStage16_2gUi',
            '16.2G.0'
        );
        addScript(
            'script[data-nevo-stage16-2g-ui]',
            './js/stage16-2g-telegram-ui.js?v=16.2I.1',
            'nevoStage16_2gUi',
            '16.2I.1',
            { async: false }
        );
    }

    function loadControlPlane() {
        if (!isMarketplace && !isSuperadmin) return;
        addScript(
            'script[data-nevo-control-plane-runtime]',
            './js/control-plane-runtime.js?v=16.1.0',
            'nevoControlPlaneRuntime',
            '16.1.0',
            { async: true }
        );
    }

    function loadSellerWorkspace() {
        if (!isMarketplace) return;

        addScript(
            'script[data-nevo-seller-workspace-runtime]',
            './js/seller-workspace-runtime.js?v=16.2.0',
            'nevoSellerWorkspaceRuntime',
            '16.2.0',
            { async: true }
        );
        addScript(
            'script[data-nevo-seller-products-runtime]',
            './js/seller-workspace-products.js?v=16.2I.1',
            'nevoSellerProductsRuntime',
            '16.2I.1',
            { async: true }
        );
        addScript(
            'script[data-nevo-seller-profile-runtime]',
            './js/seller-workspace-profile.js?v=16.2I.1',
            'nevoSellerProfileRuntime',
            '16.2I.1',
            { async: true }
        );

        function loadSellerNavigationStability() {
            addScript(
                'script[data-nevo-seller-navigation-stability]',
                './js/seller-navigation-stability.js?v=16.2F.0',
                'nevoSellerNavigationStability',
                '16.2F.0',
                { async: false }
            );
        }

        function loadSellerPolish() {
            const existing = document.querySelector('script[data-nevo-seller-polish-runtime]');
            if (existing) {
                if (window.NEVO_SELLER_TELEGRAM) loadSellerNavigationStability();
                else existing.addEventListener('load', loadSellerNavigationStability, { once: true });
                return;
            }
            addScript(
                'script[data-nevo-seller-polish-runtime]',
                './js/seller-workspace-polish.js?v=16.2I.1',
                'nevoSellerPolishRuntime',
                '16.2I.1',
                { async: true, load: loadSellerNavigationStability, error: loadSellerNavigationStability }
            );
        }

        const existingNative = document.querySelector('script[data-nevo-seller-telegram-runtime]');
        if (!existingNative) {
            addScript(
                'script[data-nevo-seller-telegram-runtime]',
                './js/seller-workspace-telegram.js?v=16.2F.0',
                'nevoSellerTelegramRuntime',
                '16.2F.0',
                { async: false, load: loadSellerPolish, error: loadSellerNavigationStability }
            );
        } else if (window.NEVO_SELLER_TELEGRAM) {
            loadSellerPolish();
        } else {
            existingNative.addEventListener('load', loadSellerPolish, { once: true });
        }
    }

    function loadDzBrandRuntime() {
        addScript(
            'script[data-dz-brand-runtime-loader]',
            './js/dz-brand-runtime.js?v=' + encodeURIComponent(DZ_BRAND_BUILD),
            'dzBrandRuntimeLoader',
            DZ_BRAND_BUILD,
            { async: false }
        );
    }

    function loadDzEarlyLaunchTariffs() {
        addScript(
            'script[data-dz-early-launch-tariffs-loader]',
            './js/dz-early-launch-tariffs.js?v=' + encodeURIComponent(DZ_EARLY_LAUNCH_BUILD),
            'dzEarlyLaunchTariffsLoader',
            DZ_EARLY_LAUNCH_BUILD,
            { async: false }
        );
    }

    function loadDzPaymentKillSwitch() {
        addScript(
            'script[data-dz-payment-kill-switch-loader]',
            './js/dz-payment-kill-switch.js?v=' + encodeURIComponent(DZ_PAYMENT_KILL_SWITCH_BUILD),
            'dzPaymentKillSwitchLoader',
            DZ_PAYMENT_KILL_SWITCH_BUILD,
            { async: false }
        );
    }

    function loadDzStage16_5() {
        if (isAdmin || isSuperadmin) return;

        addStyle(
            'link[data-dz-stage16-5-style-loader]',
            './css/stage16-5-size-fit.css?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD),
            'dzStage16_5StyleLoader',
            DZ_STAGE16_5_BUILD
        );
        addStyle(
            'link[data-dz-stage16-5-2-style]',
            './css/stage16-5-2-editor-canonical.css?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD),
            'dzStage16_5_2Style',
            DZ_STAGE16_5_BUILD
        );
        addStyle(
            'link[data-dz-stage16-5-4-style]',
            './css/stage16-5-4-category-sizing.css?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD),
            'dzStage16_5_4Style',
            DZ_STAGE16_5_BUILD
        );
        addStyle(
            'link[data-dz-stage16-5-5-style]',
            './css/stage16-5-5-buyer-variant-ux.css?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD),
            'dzStage16_5_5Style',
            DZ_STAGE16_5_BUILD
        );
        addScript(
            'script[data-dz-stage16-5-seller-loader]',
            './js/stage16-5-seller-size-fit.js?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD),
            'dzStage16_5SellerLoader',
            DZ_STAGE16_5_BUILD,
            { async: false }
        );
        addScript(
            'script[data-dz-stage16-5-editor-guard-loader]',
            './js/stage16-5-editor-dirty-guard.js?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD),
            'dzStage16_5EditorGuardLoader',
            DZ_STAGE16_5_BUILD,
            { async: false }
        );
        addScript(
            'script[data-dz-stage16-5-buyer-loader]',
            './js/stage16-5-buyer-size-fit.js?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD),
            'dzStage16_5BuyerLoader',
            DZ_STAGE16_5_BUILD,
            { async: false }
        );
        addScript(
            'script[data-dz-stage16-5-2-editor-loader]',
            './js/stage16-5-2-editor-canonical.js?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD),
            'dzStage16_5_2EditorLoader',
            DZ_STAGE16_5_BUILD,
            { async: false }
        );
    }

    loadStage16_2g();
    loadControlPlane();
    loadSellerWorkspace();
    loadDzBrandRuntime();
    loadDzEarlyLaunchTariffs();
    loadDzPaymentKillSwitch();
    loadDzStage16_5();
    document.documentElement.dataset.dzFrontendComposition = BUILD;
})();
'''


def create_composition() -> None:
    path = ROOT / 'webapp/js/frontend-composition.js'
    if path.exists():
        raise SystemExit('STAGE17_6_PATCH_FAIL: frontend-composition.js already exists')
    path.write_text(COMPOSITION, encoding='utf-8')


def patch_html() -> None:
    targets = {
        'webapp/index.html': '<script src="./js/runtime-stability.js?v=3C.34.0"></script>\n',
        'webapp/admin.html': '    <script src="./js/runtime-stability.js?v=3C.19.5"></script>\n',
        'webapp/superadmin.html': '    <script src="./js/runtime-stability.js?v=3C.19.5"></script>\n',
    }
    for path, anchor in targets.items():
        text = read(path)
        insertion = anchor + ('    ' if path != 'webapp/index.html' else '') + '<script src="./js/frontend-composition.js?v=17.6.0"></script>\n'
        text = replace_once(text, anchor, insertion, f'{path} composition include')
        write(path, text)


def patch_regressions() -> None:
    path = 'scripts/stage16_2g_telegram_ui_polish_regression_check.js'
    text = read(path)
    text = replace_once(text, "const config = read('webapp/js/config.js');", "const composition = read('webapp/js/frontend-composition.js');", '16.2G owner read')
    text = replace_once(text, "  config.includes('stage16-2g-telegram-ui.css?v=16.2G.0') &&\n  config.includes('stage16-2g-telegram-ui.js?v=16.2I.1') &&\n  config.includes(\"runtime.dataset.nevoStage16_2gUi = '16.2I.1'\"),", "  composition.includes('stage16-2g-telegram-ui.css?v=16.2G.0') &&\n  composition.includes('stage16-2g-telegram-ui.js?v=16.2I.1') &&\n  composition.includes(\"'nevoStage16_2gUi',\") &&\n  composition.includes(\"'16.2I.1'\"),", '16.2G loader assertion')
    write(path, text)

    path = 'scripts/stage16_1_home_control_plane_regression_check.js'
    text = read(path)
    text = replace_once(text, "const apiClient = read('webapp/js/api-client.js');\n", "const apiClient = read('webapp/js/api-client.js');\nconst composition = read('webapp/js/frontend-composition.js');\n", '16.1 composition read')
    text = replace_once(text, "assert(apiClient.includes('control-plane-runtime.js?v=16.1.0'), 'Control Plane browser bootstrap missing');", "assert(composition.includes('control-plane-runtime.js?v=16.1.0'), 'Control Plane browser bootstrap missing');", '16.1 loader owner')
    write(path, text)

    path = 'scripts/stage16_2f_telegram_only_hardening_regression_check.js'
    text = read(path)
    text = replace_once(text, "const apiClient = read('webapp/js/api-client.js');\n", "const apiClient = read('webapp/js/api-client.js');\nconst composition = read('webapp/js/frontend-composition.js');\n", '16.2F composition read')
    text = replace_once(text, "  apiClient.includes('seller-workspace-telegram.js?v=16.2F.0') &&\n  apiClient.includes('seller-workspace-polish.js?v=16.2I.1') &&\n  apiClient.includes('seller-navigation-stability.js?v=16.2F.0') &&\n  !apiClient.includes('NevoGuardedMutationObserver'),", "  composition.includes('seller-workspace-telegram.js?v=16.2F.0') &&\n  composition.includes('seller-workspace-polish.js?v=16.2I.1') &&\n  composition.includes('seller-navigation-stability.js?v=16.2F.0') &&\n  !composition.includes('NevoGuardedMutationObserver'),", '16.2F loader owner')
    write(path, text)

    path = 'scripts/stage16_5_inventory_size_fit_regression_check.js'
    text = read(path)
    text = replace_once(text, "const runtime = read('webapp/js/runtime-stability.js');", "const composition = read('webapp/js/frontend-composition.js');", '16.5 composition read')
    for old, new in (
        ("requireTrue(runtime.includes(\"const DZ_STAGE16_5_BUILD = '16.5.5'\"),", "requireTrue(composition.includes(\"const DZ_STAGE16_5_BUILD = '16.5.5'\"),"),
        ("requireTrue(runtime.includes('stage16-5-seller-size-fit.js'),", "requireTrue(composition.includes('stage16-5-seller-size-fit.js'),"),
        ("requireTrue(runtime.includes('stage16-5-editor-dirty-guard.js'),", "requireTrue(composition.includes('stage16-5-editor-dirty-guard.js'),"),
        ("requireTrue(runtime.includes('stage16-5-buyer-size-fit.js'),", "requireTrue(composition.includes('stage16-5-buyer-size-fit.js'),"),
        ("requireTrue(runtime.includes('stage16-5-size-fit.css'),", "requireTrue(composition.includes('stage16-5-size-fit.css'),"),
        ("requireTrue(runtime.includes(\"/(?:admin|superadmin)\\\\.html$/i\"), 'Stage 16.5 runtime must stay out of legacy admin and superadmin pages');", "requireTrue(composition.includes('isAdmin || isSuperadmin'), 'Stage 16.5 composition must stay out of legacy admin and superadmin pages');"),
    ):
        text = replace_once(text, old, new, f'16.5 assertion {old[:50]}')
    write(path, text)

    path = 'scripts/dz_brand_cutover_regression_check.py'
    text = read(path)
    old = "    runtime = text(WEBAPP / \"js\" / \"runtime-stability.js\")\n    require(\"dz-brand-runtime.js\" in runtime, \"shared runtime must load DZ compatibility runtime\")\n    require(\"dz-early-launch-tariffs.js\" in runtime, \"shared runtime must load early-launch tariff surface\")\n    require(\"window.NEVO_RUNTIME = Object.freeze\" in runtime, \"proven internal runtime contract must remain\")"
    new = "    runtime = text(WEBAPP / \"js\" / \"runtime-stability.js\")\n    composition = text(WEBAPP / \"js\" / \"frontend-composition.js\")\n    require(\"dz-brand-runtime.js\" in composition, \"frontend composition must load DZ compatibility runtime\")\n    require(\"dz-early-launch-tariffs.js\" in composition, \"frontend composition must load early-launch tariff surface\")\n    require(\"window.NEVO_RUNTIME = Object.freeze\" in runtime, \"proven internal runtime contract must remain\")"
    text = replace_once(text, old, new, 'brand loader ownership')
    write(path, text)

    path = 'scripts/stage17_1_legacy_payment_kill_switch_regression_check.py'
    text = read(path)
    text = replace_once(text, 'runtime = read("webapp/js/runtime-stability.js")\n', 'runtime = read("webapp/js/runtime-stability.js")\ncomposition = read("webapp/js/frontend-composition.js")\n', '17.1 composition read')
    text = replace_once(text, '    "dz-payment-kill-switch.js" in runtime and "loadDzPaymentKillSwitch();" in runtime,\n    "shared runtime must load the payment kill switch on standalone admin pages",', '    "dz-payment-kill-switch.js" in composition and "loadDzPaymentKillSwitch();" in composition,\n    "frontend composition must load the payment kill switch on standalone admin pages",', '17.1 loader owner')
    text = replace_once(text, '    "DZ_PAYMENT_KILL_SWITCH_BUILD = \'17.1.0\'" in runtime,\n    "runtime cache busting must track the Stage 17.1 kill switch build",', '    "DZ_PAYMENT_KILL_SWITCH_BUILD = \'17.1.0\'" in composition,\n    "composition cache busting must track the Stage 17.1 kill switch build",', '17.1 cache owner')
    write(path, text)


def create_stage_regression() -> None:
    content = r'''from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding='utf-8')


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


config = read('webapp/js/config.js')
api_client = read('webapp/js/api-client.js')
runtime = read('webapp/js/runtime-stability.js')
composition = read('webapp/js/frontend-composition.js')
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
for asset in ('dz-brand-runtime.js', 'dz-early-launch-tariffs.js', 'dz-payment-kill-switch.js', 'stage16-5-seller-size-fit.js', 'stage16-5-buyer-size-fit.js'):
    require(asset not in runtime, f'runtime-stability.js must not own feature asset: {asset}')
require('window.NEVO_RUNTIME = Object.freeze' in runtime, 'runtime-stability.js must retain the proven NEVO_RUNTIME contract')

# One explicit composition owner preserves all proven feature bundles.
required_assets = (
    'stage16-2g-telegram-ui.css?v=16.2G.0',
    'stage16-2g-telegram-ui.js?v=16.2I.1',
    'control-plane-runtime.js?v=16.1.0',
    'seller-workspace-runtime.js?v=16.2.0',
    'seller-workspace-products.js?v=16.2I.1',
    'seller-workspace-profile.js?v=16.2I.1',
    'seller-workspace-telegram.js?v=16.2F.0',
    'seller-workspace-polish.js?v=16.2I.1',
    'seller-navigation-stability.js?v=16.2F.0',
    'dz-brand-runtime.js',
    'dz-early-launch-tariffs.js',
    'dz-payment-kill-switch.js',
    'stage16-5-size-fit.css',
    'stage16-5-seller-size-fit.js',
    'stage16-5-editor-dirty-guard.js',
    'stage16-5-buyer-size-fit.js',
    'stage16-5-2-editor-canonical.js',
)
for asset in required_assets:
    require(asset in composition, f'composition owner missing asset: {asset}')

require("const BUILD = '17.6.0'" in composition, 'composition build marker missing')
require("const isMarketplace" in composition and "const isAdmin" in composition and "const isSuperadmin" in composition, 'composition path scopes missing')
require('if (!isMarketplace && !isSuperadmin) return;' in composition, 'Control Plane path scope changed')
require('if (!isMarketplace) return;' in composition, 'marketplace-only feature scope missing')
require('if (isAdmin || isSuperadmin) return;' in composition, 'Stage 16.5 admin/superadmin exclusion missing')
require('loadSellerPolish' in composition and 'loadSellerNavigationStability' in composition, 'seller load dependency chain missing')
require("window.NEVO_SELLER_TELEGRAM" in composition, 'seller native readiness branch missing')

# Composition must remain loader-only.
for forbidden in ('apiJson(', 'apiFetch(', 'createClient(', '.from(', '.rpc(', 'service_role', 'sb_secret_', 'new MutationObserver', 'setInterval('):
    require(forbidden not in composition, f'composition must not own data/business/runtime polling: {forbidden}')

include = '<script src="./js/frontend-composition.js?v=17.6.0"></script>'
for name, html in (('index', index), ('admin', admin), ('superadmin', superadmin)):
    require(html.count(include) == 1, f'{name} must include frontend composition exactly once')
    require(html.index('runtime-stability.js') < html.index('frontend-composition.js'), f'{name} composition must load after runtime-stability')

print('STAGE17_6_FRONTEND_COMPOSITION_OK')
'''
    path = ROOT / 'scripts/stage17_6_frontend_composition_regression_check.py'
    if path.exists():
        raise SystemExit('STAGE17_6_PATCH_FAIL: Stage 17.6 regression already exists')
    path.write_text(content, encoding='utf-8')


def patch_ci() -> None:
    path = '.github/workflows/nevo-regression.yml'
    text = read(path)
    text = replace_once(
        text,
        '            scripts/stage17_5b_visual_consistency_regression_check.py\n',
        '            scripts/stage17_5b_visual_consistency_regression_check.py \\\n            scripts/stage17_6_frontend_composition_regression_check.py\n',
        'CI python syntax Stage17.6',
    )
    text = replace_once(
        text,
        '          node --check webapp/js/api-client.js\n',
        '          node --check webapp/js/api-client.js\n          node --check webapp/js/frontend-composition.js\n',
        'CI composition JS syntax',
    )
    text = replace_once(
        text,
        '      - name: Stage 17.5B visual consistency regression\n        run: python scripts/stage17_5b_visual_consistency_regression_check.py\n',
        '      - name: Stage 17.5B visual consistency regression\n        run: python scripts/stage17_5b_visual_consistency_regression_check.py\n\n      - name: Stage 17.6 frontend composition regression\n        run: python scripts/stage17_6_frontend_composition_regression_check.py\n',
        'CI Stage17.6 run',
    )
    write(path, text)


def main() -> None:
    patch_config()
    patch_api_client()
    patch_runtime()
    create_composition()
    patch_html()
    patch_regressions()
    create_stage_regression()
    patch_ci()
    print('STAGE17_6_PATCH_OK')


if __name__ == '__main__':
    main()
