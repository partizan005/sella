from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def write(path: str, value: str) -> None:
    (ROOT / path).write_text(value, encoding="utf-8")


def replace_once(value: str, old: str, new: str, label: str) -> str:
    count = value.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one match, found {count}")
    return value.replace(old, new, 1)


def replace_function(value: str, name: str, next_name: str, replacement: str) -> str:
    pattern = re.compile(
        rf"    function {re.escape(name)}\([^\n]*\) \{{.*?\n    \}}\n\n    function {re.escape(next_name)}\(",
        re.S,
    )
    match = pattern.search(value)
    if not match:
        raise RuntimeError(f"function block not found: {name} -> {next_name}")
    return value[:match.start()] + replacement.rstrip() + f"\n\n    function {next_name}(" + value[match.end():]


# ---------------------------------------------------------------------------
# Seller editor: automatic size guide, safe legacy inventory, custom colors.
# ---------------------------------------------------------------------------
seller_path = "webapp/js/stage16-5-seller-size-fit.js"
seller = read(seller_path)
seller = seller.replace("const BUILD = '16.5.0';", "const BUILD = '16.5.1';", 1)

helper_marker = """    function extra(product) {\n"""
helpers = r'''    const CLOTHES_STANDARD = Object.freeze({
        XXS: { chest: '76–80', waist: '56–60', hips: '82–86' },
        XS: { chest: '80–84', waist: '60–64', hips: '86–90' },
        S: { chest: '84–88', waist: '64–68', hips: '90–94' },
        M: { chest: '88–92', waist: '68–72', hips: '94–98' },
        L: { chest: '92–96', waist: '72–76', hips: '98–102' },
        XL: { chest: '96–100', waist: '76–80', hips: '102–106' },
        XXL: { chest: '100–104', waist: '80–84', hips: '106–110' },
        '3XL': { chest: '104–108', waist: '84–88', hips: '110–114' }
    });
    const SHOE_STANDARD = Object.freeze({
        '35': '22.5', '36': '23', '37': '23.5', '38': '24.5', '39': '25',
        '40': '25.5', '41': '26.5', '42': '27', '43': '27.5', '44': '28.5',
        '45': '29', '46': '30'
    });

    function automaticSizeChart(category, sizeValues) {
        const rows = [];
        for (const rawSize of (sizeValues || []).slice(0, 40)) {
            const size = clean(rawSize, 50);
            if (!size) continue;
            if (category === 'shoes') {
                const foot_cm = SHOE_STANDARD[size];
                if (foot_cm) rows.push({ size, foot_cm });
                continue;
            }
            if (category === 'clothes') {
                const standard = CLOTHES_STANDARD[size.toUpperCase()];
                if (standard) rows.push({ size, ...standard });
            }
        }
        return { type: category, source: 'dz_standard', rows };
    }

    function sizeChartSummary(item, category) {
        if (category === 'shoes') return `Стопа ${item.foot_cm} см`;
        return `Грудь ${item.chest} · талия ${item.waist} · бёдра ${item.hips}`;
    }

'''
seller = replace_once(seller, helper_marker, helpers + helper_marker, "insert automatic size helpers")

render_chart = r'''    function renderChart(section, product, preserve) {
        const overlay = editor();
        if (!overlay) return;
        const category = clean(fieldByLabel(overlay, 'Категория')?.value, 50);
        const sizeValues = optionsList(fieldByLabel(overlay, 'Размеры через')?.value);
        const host = section.querySelector('[data-dz-size-chart-host]');
        const intro = section.querySelector('[data-dz-size-chart-intro]');
        if (!host || !intro) return;
        host.replaceChildren();
        section.hidden = !['clothes', 'shoes'].includes(category);
        if (section.hidden) return;
        if (!sizeValues.length) {
            intro.textContent = 'Добавьте размеры товара — DZ подключит сетку автоматически.';
            host.appendChild(el('div', 'dz-size-chart-empty', 'Размеры пока не добавлены.'));
            return;
        }

        const chart = automaticSizeChart(category, sizeValues);
        intro.textContent = chart.rows.length
            ? 'Продавцу ничего заполнять не нужно — используется стандартная ориентировочная сетка DZ.'
            : 'Размеры сохранены. Для этой системы обозначений дополнительные мерки не требуются.';

        const preview = el('div', 'dz-auto-size-chart');
        const head = el('div', 'dz-auto-size-chart-head');
        head.append(el('strong', '', 'Размерная сетка'), el('span', '', 'Автоматически'));
        preview.appendChild(head);
        if (chart.rows.length) {
            chart.rows.forEach(item => {
                const row = el('div', 'dz-auto-size-chart-row');
                row.append(el('strong', '', item.size), el('span', '', sizeChartSummary(item, category)));
                preview.appendChild(row);
            });
        } else {
            const row = el('div', 'dz-auto-size-chart-row');
            row.append(el('strong', '', 'Размеры'), el('span', '', sizeValues.join(' · ')));
            preview.appendChild(row);
        }
        host.appendChild(preview);
    }'''
seller = replace_function(seller, "renderChart", "buildSizeFitSection", render_chart)

read_payload = r'''    function readSizeFitPayload() {
        const overlay = editor();
        const section = overlay?.querySelector('[data-dz-size-fit-editor]');
        if (!section) return null;
        const category = clean(fieldByLabel(overlay, 'Категория')?.value, 50);
        if (!['clothes', 'shoes'].includes(category)) return { behavior: '', chart: null };
        const selected = section.querySelector('[data-size-behavior].is-selected');
        const behavior = FIT_VALUES.has(selected?.dataset.sizeBehavior) ? selected.dataset.sizeBehavior : '';
        const sizeValues = optionsList(fieldByLabel(overlay, 'Размеры через')?.value);
        const chart = automaticSizeChart(category, sizeValues);
        return {
            behavior,
            chart: chart.rows.length ? chart : null
        };
    }'''
seller = replace_function(seller, "readSizeFitPayload", "mergeSizeFit", read_payload)

update_migration = r'''    function updateMigrationStatus() {
        if (!activeMigration) return;
        if (!activeMigration.prepared) {
            activeMigration.status.classList.remove('is-ok');
            activeMigration.status.classList.add('is-warning');
            activeMigration.status.textContent = 'Нажмите «Распределить по цветам», затем укажите реальные количества.';
            return;
        }
        const diff = migrationDiff();
        activeMigration.status.classList.toggle('is-ok', diff.length === 0);
        activeMigration.status.classList.toggle('is-warning', diff.length > 0);
        if (!diff.length) {
            activeMigration.status.textContent = 'Готово: остаток каждого размера сохранён без изменения количества.';
            return;
        }
        const details = diff.slice(0, 8)
            .map(item => `${item.size}: нужно ${item.oldStock}, сейчас ${item.newStock}`)
            .join(' · ');
        activeMigration.status.textContent = `Распределите остаток отдельно по каждому размеру: ${details}${diff.length > 8 ? ' …' : ''}`;
    }'''
seller = replace_function(seller, "updateMigrationStatus", "installMigration", update_migration)

install_migration = r'''    function installMigration(overlay, product) {
        activeMigration = null;
        overlay?.querySelector('[data-dz-legacy-inventory]')?.remove();
        const id = product?.id != null ? String(product.id) : '';
        if (!id) return;
        const old = oldStockBySize(variantsByProduct.get(id) || []);
        if (!old.size) return;
        const inventory = Array.from(overlay.querySelectorAll('.swp-section')).find(section =>
            clean(section.querySelector('.swp-section-title')?.textContent, 100) === 'Размеры, цвета и остатки');
        if (!inventory) return;

        const notice = el('div', 'dz-legacy-inventory');
        notice.dataset.dzLegacyInventory = BUILD;
        notice.dataset.dzLegacyPrepared = '0';
        const title = inventory.querySelector('.swp-section-title');
        title?.insertAdjacentElement('afterend', notice);

        notice.appendChild(el('strong', '', 'Старые остатки по размерам'));
        notice.appendChild(el(
            'p',
            '',
            `Это остаток товара «${clean(product?.name, 80) || 'Товар'}» из старой схемы, где цвет не учитывался отдельно. Числа ниже — количество штук по размеру, а не номера SKU.`
        ));
        const chips = el('div', 'dz-legacy-inventory-chips');
        [...old.entries()]
            .sort((a, b) => String(a[0]).localeCompare(String(b[0]), 'ru', { numeric: true }))
            .forEach(([size, stock]) => chips.appendChild(el('span', '', `${size} — ${stock} шт.`)));

        const rebuild = Array.from(inventory.querySelectorAll('button')).find(button =>
            clean(button.textContent, 120).startsWith('Перестроить варианты'));
        const start = el('button', 'dz-legacy-start', 'Распределить по цветам');
        start.type = 'button';
        const status = el('div', 'dz-legacy-inventory-status');
        notice.append(chips, start, status);

        activeMigration = { id, overlay, old, status, notice, rebuild, prepared: false };
        start.addEventListener('click', () => {
            if (!activeMigration || activeMigration.id !== id) return;
            activeMigration.prepared = true;
            notice.dataset.dzLegacyPrepared = '1';
            rebuild?.click();
            window.requestAnimationFrame(updateMigrationStatus);
            try { window.hapticSelection?.(); } catch (_) {}
        });
        updateMigrationStatus();

        const host = inventory.querySelector('.swp-variant-grid');
        if (host && host.dataset.dzLegacyBound !== BUILD) {
            host.dataset.dzLegacyBound = BUILD;
            host.addEventListener('input', updateMigrationStatus);
        }
    }'''
seller = replace_function(seller, "installMigration", "attachEditor", install_migration)

color_helpers = r'''    const COMMON_COLORS = Object.freeze([
        ['Чёрный', '#111111'], ['Белый', '#ffffff'], ['Серый', '#8e8e93'],
        ['Бежевый', '#d6c4aa'], ['Коричневый', '#8b5e3c'], ['Красный', '#ff3b30'],
        ['Розовый', '#ff8fab'], ['Синий', '#3478f6'], ['Зелёный', '#34c759'], ['Хаки', '#78866b']
    ]);

    function colorVisual(value) {
        const normalized = clean(value, 50);
        if (/^#[0-9a-f]{6}$/i.test(normalized)) return normalized;
        const found = COMMON_COLORS.find(([name]) => name.toLocaleLowerCase('ru-RU') === normalized.toLocaleLowerCase('ru-RU'));
        return found ? found[1] : '#c7c7cc';
    }

    function installColorEditor(overlay) {
        const input = fieldByLabel(overlay, 'Цвета через');
        const field = input?.closest('.swp-field');
        if (!input || !field) return;
        field.querySelector('[data-dz-color-editor]')?.remove();
        const label = field.querySelector(':scope > span');
        if (label) label.textContent = 'Цвета';
        input.hidden = true;
        input.tabIndex = -1;

        let selected = optionsList(input.value);
        const host = el('div', 'dz-color-editor');
        host.dataset.dzColorEditor = BUILD;
        const selectedHost = el('div', 'dz-color-selected');
        const palette = el('div', 'dz-color-palette');
        const customRow = el('div', 'dz-color-custom-row');
        const customInput = el('input', 'dz-color-custom-input');
        customInput.type = 'text'; customInput.maxLength = 50; customInput.placeholder = 'Например: Молочный';
        const picker = el('input', 'dz-color-custom-picker');
        picker.type = 'color'; picker.value = '#635BFF'; picker.title = 'Выбрать свой оттенок';
        const add = el('button', 'dz-color-add', 'Добавить цвет');
        add.type = 'button';
        customRow.append(customInput, picker, add);
        host.append(selectedHost, palette, customRow);
        field.appendChild(host);

        const same = (a, b) => a.toLocaleLowerCase('ru-RU') === b.toLocaleLowerCase('ru-RU');
        const has = value => selected.some(item => same(item, value));
        const sync = () => {
            input.value = selected.join(',');
            input.dispatchEvent(new Event('input', { bubbles: true }));
            input.dispatchEvent(new Event('change', { bubbles: true }));
            const legacy = overlay.querySelector('[data-dz-legacy-inventory]');
            if (legacy) {
                legacy.dataset.dzLegacyPrepared = '0';
                if (activeMigration) activeMigration.prepared = false;
                updateMigrationStatus();
            } else {
                const inventory = Array.from(overlay.querySelectorAll('.swp-section')).find(section =>
                    clean(section.querySelector('.swp-section-title')?.textContent, 100) === 'Размеры, цвета и остатки');
                const rebuild = Array.from(inventory?.querySelectorAll('button') || []).find(button =>
                    clean(button.textContent, 120).startsWith('Перестроить варианты'));
                rebuild?.click();
            }
            render();
        };
        const toggle = value => {
            const cleanValue = clean(value, 50);
            if (!cleanValue) return;
            selected = has(cleanValue)
                ? selected.filter(item => !same(item, cleanValue))
                : [...selected, cleanValue].slice(0, 30);
            sync();
            try { window.hapticSelection?.(); } catch (_) {}
        };
        const render = () => {
            selectedHost.replaceChildren();
            if (!selected.length) selectedHost.appendChild(el('span', 'dz-size-fit-help', 'Цвета пока не добавлены.'));
            selected.forEach(value => {
                const chip = el('button', 'dz-color-chip'); chip.type = 'button';
                const dot = el('i', 'dz-color-dot'); dot.style.setProperty('--dz-color', colorVisual(value));
                chip.append(dot, document.createTextNode(value), el('span', 'dz-color-remove', '×'));
                chip.addEventListener('click', () => toggle(value));
                selectedHost.appendChild(chip);
            });
            palette.replaceChildren();
            COMMON_COLORS.forEach(([name, hex]) => {
                const button = el('button', 'dz-color-palette-button' + (has(name) ? ' is-selected' : ''));
                button.type = 'button';
                const dot = el('i', 'dz-color-dot'); dot.style.setProperty('--dz-color', hex);
                button.append(dot, document.createTextNode(name));
                button.addEventListener('click', () => toggle(name));
                palette.appendChild(button);
            });
        };
        const addCustom = () => {
            const value = clean(customInput.value, 50) || String(picker.value || '').toUpperCase();
            if (!value || has(value)) return;
            selected = [...selected, value].slice(0, 30);
            customInput.value = '';
            sync();
        };
        add.addEventListener('click', addCustom);
        customInput.addEventListener('keydown', event => {
            if (event.key === 'Enter') { event.preventDefault(); addCustom(); }
        });
        render();
    }

'''
seller = replace_once(seller, "    function attachEditor(product) {\n", color_helpers + "    function attachEditor(product) {\n", "insert color editor")
seller = replace_once(
    seller,
    "        installMigration(overlay, product);\n",
    "        installMigration(overlay, product);\n        installColorEditor(overlay);\n",
    "attach color editor",
)

# New-product editor must never inherit a previous product migration context.
old_editor_open = """        document.addEventListener('nevo:seller-product-editor-open', () => requestAnimationFrame(() => {\n            const overlay = editor();\n            attachEditor(inferProduct(overlay));\n            pendingProduct = null;\n        }));\n"""
new_editor_open = """        document.addEventListener('nevo:seller-product-editor-open', () => requestAnimationFrame(() => {\n            const overlay = editor();\n            const isNewProduct = Boolean(overlay?.querySelector('.swp-delete-button')?.hidden);\n            const product = isNewProduct ? null : inferProduct(overlay);\n            pendingProduct = null;\n            attachEditor(product);\n        }));\n"""
seller = replace_once(seller, old_editor_open, new_editor_open, "new product identity guard")

old_save_guard = r'''            const diff = migrationDiff();
            if (!diff.length) return;
            const lines = diff.slice(0, 12).map(item => `${item.size}: было ${item.oldStock}, указано ${item.newStock}`).join('\n');
            const more = diff.length > 12 ? `\n…ещё ${diff.length - 12}` : '';
            if (!window.confirm(`Проверьте распределение старого остатка:\n${lines}${more}\n\nСохранить новые количества?`)) {
                event.preventDefault(); event.stopImmediatePropagation();
            }'''
new_save_guard = r'''            if (!activeMigration.prepared) {
                event.preventDefault(); event.stopImmediatePropagation();
                window.showToast?.('Сначала распределите старые остатки по цветам.');
                updateMigrationStatus();
                return;
            }
            const diff = migrationDiff();
            if (!diff.length) return;
            event.preventDefault(); event.stopImmediatePropagation();
            updateMigrationStatus();
            window.showToast?.('Распределите остаток отдельно по каждому размеру.');'''
seller = replace_once(seller, old_save_guard, new_save_guard, "strict per-size save guard")

# Load the Telegram-native repair stylesheet from the already-loaded Stage 16.5 module.
install_marker = """        installed = true;\n        const originalApiJson = window.apiJson;\n"""
install_replacement = """        installed = true;\n        if (!document.querySelector('link[data-dz-stage16-5-1-style]')) {\n            const style = document.createElement('link');\n            style.rel = 'stylesheet';\n            style.href = './css/stage16-5-1-product-editor.css?v=16.5.1';\n            style.dataset.dzStage16_5_1Style = '16.5.1';\n            document.head.appendChild(style);\n        }\n        const originalApiJson = window.apiJson;\n"""
seller = replace_once(seller, install_marker, install_replacement, "repair stylesheet loader")

# Canonical bot deep-link target: main Mini App -> Seller Workspace -> orders.
launch_helpers = r'''    const SELLER_LAUNCH_VIEWS = new Set(['dashboard', 'products', 'orders', 'stats', 'profile']);

    function openSellerLaunchIntent(attempt) {
        const params = new URLSearchParams(window.location.search);
        if (params.get('page') !== 'seller') return;
        const requested = clean(params.get('seller_view'), 30);
        const view = SELLER_LAUNCH_VIEWS.has(requested) ? requested : 'dashboard';
        if (window.NEVO_SELLER_WORKSPACE && window._currentSellerProfile) {
            window.NEVO_SELLER_WORKSPACE.open(view);
            return;
        }
        if ((attempt || 0) < 180) window.setTimeout(() => openSellerLaunchIntent((attempt || 0) + 1), 75);
    }

'''
seller = replace_once(seller, "    function boot(attempt) {\n", launch_helpers + "    function boot(attempt) {\n", "seller launch helper")
seller = replace_once(
    seller,
    "        document.documentElement.dataset.dzStage16_5Seller = BUILD;\n        return true;\n",
    "        document.documentElement.dataset.dzStage16_5Seller = BUILD;\n        openSellerLaunchIntent(0);\n        return true;\n",
    "seller launch install",
)
write(seller_path, seller)

# Buyer copy distinguishes seller-entered charts from automatic DZ standard charts.
buyer_path = "webapp/js/stage16-5-buyer-size-fit.js"
buyer = read(buyer_path)
buyer = buyer.replace("const BUILD = '16.5.0';", "const BUILD = '16.5.1';", 1)
buyer = buyer.replace(
    "true_to_size: ['Размер в размер', 'Соответствует размерной сетке продавца.']",
    "true_to_size: ['Размер в размер', 'Соответствует размерной сетке.']",
    1,
)
buyer = replace_once(
    buyer,
    "        return rows.length ? { type: category, rows } : null;\n",
    "        return rows.length ? { type: category, source: clean(source.source, 30) || 'seller', rows } : null;\n",
    "buyer chart source",
)
old_note = """        if (note) note.textContent = config\n            ? `${config.title}. ${config.text} Таблица составлена продавцом для этой модели.`\n            : 'Таблица составлена продавцом для этой модели. Сверьте мерки перед выбором.';\n"""
new_note = """        const automatic = data.source === 'dz_standard';\n        if (note) {\n            const prefix = config ? `${config.title}. ${config.text} ` : '';\n            note.textContent = automatic\n                ? `${prefix}Ориентировочная стандартная сетка DZ. Для точной посадки учитывайте особенности бренда.`\n                : `${prefix}Таблица указана продавцом для этой модели.`;\n        }\n"""
buyer = replace_once(buyer, old_note, new_note, "buyer automatic chart copy")
write(buyer_path, buyer)

# ---------------------------------------------------------------------------
# Bot order notification deep link -> canonical Seller Workspace.
# ---------------------------------------------------------------------------
bot_path = "bot/bot.py"
bot = read(bot_path)
patterns = [
    (
        re.compile(r'''\tadmin_url = \(\n\t\tf"https://sella-chi\.vercel\.app/admin\.html\?"\n\t\tf"seller_id=\{seller_id\}&tab=orders"\n\t\)'''),
        '\tadmin_url = build_marketplace_url(page="seller", seller_view="orders")',
    ),
]
for pattern, replacement in patterns:
    bot, _ = pattern.subn(replacement, bot)
bot = bot.replace(
    'admin_url = f"https://sella-chi.vercel.app/admin.html?seller_id={seller_id}&tab=orders"',
    'admin_url = build_marketplace_url(page="seller", seller_view="orders")',
)
bot = bot.replace(
    'admin_url = f"https://sella-chi.vercel.app/admin.html?seller_id={seller[\'id\']}&tab=orders"',
    'admin_url = build_marketplace_url(page="seller", seller_view="orders")',
)
if "tab=orders" in bot and "admin.html" in bot:
    leftovers = [line for line in bot.splitlines() if "admin.html" in line and "orders" in line]
    if leftovers:
        raise RuntimeError(f"legacy order deep links remain: {leftovers}")
if bot.count('build_marketplace_url(page="seller", seller_view="orders")') < 3:
    raise RuntimeError("expected at least three canonical seller order deep links")
write(bot_path, bot)

# ---------------------------------------------------------------------------
# Gemini: current stable model + safe provider diagnostics.
# ---------------------------------------------------------------------------
api_path = "bot/api.py"
api = read(api_path)
model_old = '''        gemini_query = urllib.parse.urlencode({"key": api_key})\n        gemini_url = (\n            "https://generativelanguage.googleapis.com/v1beta/models/"\n            f"gemini-2.5-flash:generateContent?{gemini_query}"\n        )\n'''
model_new = '''        gemini_model = (os.getenv("GEMINI_MODEL", "gemini-3.6-flash").strip() or "gemini-3.6-flash")[:80]\n        gemini_query = urllib.parse.urlencode({"key": api_key})\n        gemini_url = (\n            "https://generativelanguage.googleapis.com/v1beta/models/"\n            f"{gemini_model}:generateContent?{gemini_query}"\n        )\n'''
api = replace_once(api, model_old, model_new, "Gemini model configuration")
error_old = '''                    if response.status != 200:\n                        print(\n                            f"[generate_description] Gemini status={response.status}",\n                            flush=True,\n                        )\n                        return web.json_response(\n                            {"ok": False, "error": "AI service error"}, status=502\n                        )\n'''
error_new = '''                    if response.status != 200:\n                        provider_error = result.get("error") if isinstance(result, dict) else None\n                        provider_error = provider_error if isinstance(provider_error, dict) else {}\n                        provider_code = str(provider_error.get("status") or provider_error.get("code") or "unknown")[:80]\n                        provider_message = re.sub(\n                            r"[\\x00-\\x1f\\x7f]+",\n                            " ",\n                            str(provider_error.get("message") or "")\n                        ).strip()[:180]\n                        print(\n                            f"[generate_description] Gemini status={response.status} model={gemini_model} "\n                            f"provider_code={provider_code} message={provider_message}",\n                            flush=True,\n                        )\n                        if response.status == 429:\n                            user_error = "Лимит AI временно исчерпан. Повторите чуть позже"\n                        elif response.status in {401, 403}:\n                            user_error = "AI сервис требует обновления доступа"\n                        elif response.status == 400:\n                            user_error = "AI не смог обработать это фото. Попробуйте другое"\n                        else:\n                            user_error = "AI временно недоступен. Повторите позже"\n                        return web.json_response(\n                            {"ok": False, "error": user_error, "code": "AI_PROVIDER_UNAVAILABLE"},\n                            status=502,\n                        )\n'''
api = replace_once(api, error_old, error_new, "Gemini diagnostics")
write(api_path, api)

# CI: compile and run the new regression gate.
workflow_path = ".github/workflows/nevo-regression.yml"
workflow = read(workflow_path)
workflow = replace_once(
    workflow,
    "            scripts/stage16_payment_core_regression_check.py\n",
    "            scripts/stage16_payment_core_regression_check.py \\\n            scripts/stage16_5_1_product_editor_regression_check.py\n",
    "Python syntax Stage 16.5.1",
)
workflow = replace_once(
    workflow,
    "      - name: Stage 16.5 inventory and size fit regression\n        run: node scripts/stage16_5_inventory_size_fit_regression_check.js\n",
    "      - name: Stage 16.5 inventory and size fit regression\n        run: node scripts/stage16_5_inventory_size_fit_regression_check.js\n\n      - name: Stage 16.5.1 product editor regression repair\n        run: python scripts/stage16_5_1_product_editor_regression_check.py\n",
    "Stage 16.5.1 workflow step",
)
write(workflow_path, workflow)

print("STAGE16_5_1_PATCH_OK")
