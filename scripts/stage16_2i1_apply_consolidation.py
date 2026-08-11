from pathlib import Path
import re

ROOT = Path.cwd()


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def write(path: str, content: str) -> None:
    (ROOT / path).write_text(content, encoding="utf-8")


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly 1 match, found {count}")
    return text.replace(old, new, 1)


def sub_once(text: str, pattern: str, replacement: str, label: str, flags: int = 0) -> str:
    updated, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly 1 regex match, found {count}")
    return updated


def must(text: str, needle: str, label: str) -> None:
    if needle not in text:
        raise RuntimeError(f"missing invariant {label}: {needle}")


def must_not(text: str, needle: str, label: str) -> None:
    if needle in text:
        raise RuntimeError(f"forbidden invariant {label}: {needle}")


# -----------------------------------------------------------------------------
# Product owner: stock, exact-SKU steppers, editor close/safety/validation/delete.
# -----------------------------------------------------------------------------
products_path = "webapp/js/seller-workspace-products.js"
products = read(products_path)

products = replace_once(products, "    const BUILD = '16.2.0';", "    const BUILD = '16.2I.1';", "products build")
products = replace_once(products, "if (!session) throw new Error('Откройте NEVO через Telegram');", "if (!session) throw new Error('Откройте DZ через Telegram');", "products visible brand")
products = replace_once(
    products,
    "    let saveButton = null;\n    let deleteButton = null;",
    "    let saveButton = null;\n    let deleteButton = null;\n    let discardOverlay = null;",
    "products editor owner state",
)

stock_helpers = """    function productStockTotal(product) {
        const productId = product && product.id != null ? String(product.id) : '';
        const variants = productId ? (variantsByProduct.get(productId) || []) : [];
        if (variants.length) {
            return variants.reduce((sum, row) => sum + Math.max(0, Number(row.stock) || 0), 0);
        }
        if (product && product.size_stock && typeof product.size_stock === 'object') {
            return Object.values(product.size_stock)
                .reduce((sum, value) => sum + Math.max(0, Number(value) || 0), 0);
        }
        return Math.max(0, Number(product && product.stock) || 0);
    }

    function productStockLabel(total) {
        if (total <= 0) return ['Нет в наличии', 'is-empty'];
        if (total <= 3) return [`Осталось ${total}`, 'is-low'];
        return [`Остаток ${total}`, ''];
    }

"""
products = replace_once(products, "    function renderList() {", stock_helpers + "    function renderList() {", "products stock helpers")
products = replace_once(
    products,
    "            copy.appendChild(node('span', '', detail || 'Товар магазина'));\n            const published = !(product.extra_fields && product.extra_fields.is_published === false);",
    "            copy.appendChild(node('span', '', detail || 'Товар магазина'));\n            const totalStock = productStockTotal(product);\n            const [stockText, stockTone] = productStockLabel(totalStock);\n            copy.appendChild(node('small', 'swp-product-stock' + (stockTone ? ' ' + stockTone : ''), stockText));\n            const published = !(product.extra_fields && product.extra_fields.is_published === false);",
    "product list canonical stock",
)

products = replace_once(
    products,
    """            row.appendChild(stock);
            host.appendChild(row);""",
    """            stock.classList.add('swe-stock-input');
            const minus = node('button', 'swe-stock-step', '−');
            const plus = node('button', 'swe-stock-step', '+');
            minus.type = plus.type = 'button';
            minus.setAttribute('aria-label', 'Уменьшить остаток');
            plus.setAttribute('aria-label', 'Увеличить остаток');
            const stepStock = delta => {
                const current = Math.max(0, Number(stock.value) || 0);
                stock.value = String(Math.max(0, current + delta));
                stock.dispatchEvent(new Event('input', { bubbles: true }));
                haptic();
            };
            minus.addEventListener('click', event => { event.preventDefault(); stepStock(-1); });
            plus.addEventListener('click', event => { event.preventDefault(); stepStock(1); });
            row.append(minus, stock, plus);
            host.appendChild(row);""",
    "exact SKU stock steppers",
)

editor_helpers = """    function validationError(message, target, focus) {
        const error = new Error(message);
        error.swpTarget = target || focus || null;
        error.swpFocus = focus || null;
        return error;
    }

    function clearValidation() {
        if (!editor) return;
        editor.querySelectorAll('.swp-invalid').forEach(element => element.classList.remove('swp-invalid'));
    }

    function showValidationError(error) {
        clearValidation();
        const target = error && error.swpTarget;
        const focus = error && error.swpFocus;
        if (target && target.classList) target.classList.add('swp-invalid');
        editorTone(error && error.message ? error.message : 'Проверьте данные товара', 'error');
        const scrollTarget = target || focus;
        if (scrollTarget && typeof scrollTarget.scrollIntoView === 'function') {
            scrollTarget.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
        if (focus && typeof focus.focus === 'function') {
            window.setTimeout(() => {
                try { focus.focus({ preventScroll: true }); }
                catch (_) { focus.focus(); }
            }, 260);
        }
        haptic('error');
    }

    function editorFingerprint() {
        if (!editorState || !editor) return '';
        const sheet = editor.querySelector('.swp-editor-sheet');
        if (!sheet) return '';
        const fields = Array.from(sheet.querySelectorAll(
            '.swp-input, .swp-select, .swp-textarea, .swp-switch-row input[type="checkbox"]'
        )).map(field => ({
            tag: field.tagName,
            type: field.type || '',
            value: field.type === 'checkbox' ? Boolean(field.checked) : String(field.value || '')
        }));
        const photos = editorState.photos.map(item => String(item.url || item.preview || item.key || ''));
        const video = editorState.videoFile
            ? [String(editorState.videoFile.name || ''), Number(editorState.videoFile.size || 0), Number(editorState.videoFile.lastModified || 0)]
            : String(editorState.videoUrl || '');
        return JSON.stringify({ fields, photos, video });
    }

    function isEditorDirty() {
        return Boolean(editorState && editorState.baseline && editorFingerprint() !== editorState.baseline);
    }

    function ensureDiscardOverlay() {
        if (discardOverlay && discardOverlay.isConnected) return discardOverlay;
        const overlay = node('div', 'swp-discard-overlay');
        overlay.hidden = true;
        const sheet = node('section', 'swp-discard-sheet');
        sheet.setAttribute('role', 'alertdialog');
        sheet.setAttribute('aria-modal', 'true');
        sheet.appendChild(node('h3', '', 'Есть несохранённые изменения'));
        sheet.appendChild(node('p', '', 'Если закрыть редактор сейчас, изменения в товаре будут потеряны.'));
        const actions = node('div', 'swp-discard-actions');
        const keep = node('button', 'swp-discard-keep', 'Продолжить редактирование');
        const discard = node('button', 'swp-discard-close', 'Закрыть без сохранения');
        keep.type = discard.type = 'button';
        keep.addEventListener('click', hideDiscardOverlay);
        discard.addEventListener('click', async () => {
            hideDiscardOverlay();
            await closeEditor();
        });
        actions.append(keep, discard);
        sheet.appendChild(actions);
        overlay.appendChild(sheet);
        overlay.addEventListener('click', event => {
            if (event.target === overlay) hideDiscardOverlay();
        });
        document.body.appendChild(overlay);
        discardOverlay = overlay;
        return overlay;
    }

    function showDiscardOverlay() {
        const overlay = ensureDiscardOverlay();
        overlay.hidden = false;
        window.requestAnimationFrame(() => overlay.classList.add('is-open'));
        haptic();
    }

    function hideDiscardOverlay() {
        if (!discardOverlay) return;
        discardOverlay.classList.remove('is-open');
        window.setTimeout(() => {
            if (discardOverlay && !discardOverlay.classList.contains('is-open')) discardOverlay.hidden = true;
        }, 180);
    }

    async function requestCloseEditor() {
        if (isEditorDirty()) {
            showDiscardOverlay();
            return;
        }
        await closeEditor();
    }

"""
products = replace_once(products, "    function validateForm() {", editor_helpers + "    function validateForm() {", "editor owner helpers")
products = replace_once(
    products,
    """    function validateForm() {
        const name = clean(editorFields.name.value, 200);
        const price = Number(editorFields.price.value);
        if (!name) throw new Error('Укажите название товара');
        if (!Number.isFinite(price) || price < 1 || price > 10000000) throw new Error('Укажите корректную цену');
        const category = editorFields.category.value;
        if (!SUBCATEGORIES[category]) throw new Error('Выберите категорию');
        if (['clothes','shoes'].includes(category) && !editorFields.audience.value) {
            throw new Error('Укажите, для кого товар');
        }
        if (!editorState.photos.length) throw new Error('Добавьте хотя бы одно фото');
        const rows = currentVariantRows();
        if (!rows.length || rows.length > 200) throw new Error('Проверьте варианты и остатки');
    }""",
    """    function validateForm() {
        const name = clean(editorFields.name.value, 200);
        const price = Number(editorFields.price.value);
        if (!name) throw validationError('Укажите название товара', editorFields.name.closest('.swp-field'), editorFields.name);
        if (!Number.isFinite(price) || price < 1 || price > 10000000) {
            throw validationError('Укажите корректную цену', editorFields.price.closest('.swp-field'), editorFields.price);
        }
        const category = editorFields.category.value;
        if (!SUBCATEGORIES[category]) {
            throw validationError('Выберите категорию', editorFields.category.closest('.swp-field'), editorFields.category);
        }
        if (['clothes','shoes'].includes(category) && !editorFields.audience.value) {
            throw validationError('Укажите, для кого товар', editorFields.audience.closest('.swp-field'), editorFields.audience);
        }
        if (!editorState.photos.length) {
            throw validationError('Добавьте хотя бы одно фото', editorFields.mediaSection, editorFields.photoButton);
        }
        const rows = currentVariantRows();
        if (!rows.length || rows.length > 200) {
            throw validationError(
                'Проверьте варианты и остатки',
                editorFields.inventorySection,
                editorFields.variantHost.querySelector('input') || editorFields.rebuild
            );
        }
    }""",
    "targeted validation owner",
)
products = replace_once(
    products,
    "        try { validateForm(); }\n        catch (error) { editorTone(error.message, 'error'); return; }",
    "        try { validateForm(); }\n        catch (error) { showValidationError(error); return; }",
    "save targeted validation",
)
products = replace_once(
    products,
    """        sheet.setAttribute('role', 'dialog');
        sheet.setAttribute('aria-modal', 'true');
        sheet.addEventListener('click', event => event.stopPropagation());""",
    """        sheet.setAttribute('role', 'dialog');
        sheet.setAttribute('aria-modal', 'true');
        sheet.addEventListener('click', event => event.stopPropagation());
        sheet.addEventListener('input', clearValidation);
        sheet.addEventListener('change', clearValidation);""",
    "editor validation lifecycle",
)
products = replace_once(
    products,
    "        close.setAttribute('aria-label', 'Закрыть');\n        close.addEventListener('click', () => closeEditor());",
    "        close.setAttribute('aria-label', 'Закрыть');\n        close.addEventListener('click', requestCloseEditor);",
    "editor close owner",
)
products = replace_once(
    products,
    """        scroll.appendChild(publication);

        sheet.appendChild(scroll);
        const footer = node('footer', 'swp-editor-footer');
        deleteButton = node('button', 'swp-delete-button', 'Удалить');
        deleteButton.type = 'button';
        deleteButton.addEventListener('click', deleteProduct);
        saveButton = node('button', 'swp-save-button', 'Сохранить');
        saveButton.type = 'button';
        saveButton.addEventListener('click', saveProduct);
        footer.append(deleteButton, saveButton);
        sheet.appendChild(footer);
        editor.appendChild(sheet);
        editor.addEventListener('click', () => closeEditor());""",
    """        scroll.appendChild(publication);

        const dangerZone = section('Удаление товара');
        dangerZone.classList.add('swp-danger-zone');
        dangerZone.appendChild(node('p', 'swp-danger-copy', 'Товар исчезнет из магазина. Это действие нельзя отменить.'));
        deleteButton = node('button', 'swp-delete-button', 'Удалить товар');
        deleteButton.type = 'button';
        deleteButton.addEventListener('click', deleteProduct);
        dangerZone.appendChild(deleteButton);
        scroll.appendChild(dangerZone);

        sheet.appendChild(scroll);
        const footer = node('footer', 'swp-editor-footer');
        saveButton = node('button', 'swp-save-button', 'Сохранить');
        saveButton.type = 'button';
        saveButton.addEventListener('click', saveProduct);
        footer.appendChild(saveButton);
        sheet.appendChild(footer);
        editor.appendChild(sheet);
        editor.addEventListener('click', requestCloseEditor);""",
    "delete safe zone",
)
products = replace_once(
    products,
    """            extraHost, mediaHost, photoInput, photoButton, aiButton, videoInput, videoLabel,
            description, sizes, colors, rebuild, variantSummary, variantHost, specs,
            published: publishedSwitch.checkbox, halal: halalSwitch.checkbox, halalRow: halalSwitch.row""",
    """            extraHost, mediaHost, photoInput, photoButton, aiButton, videoInput, videoLabel,
            mediaSection: media,
            description, sizes, colors, rebuild, variantSummary, variantHost, specs,
            inventorySection: inventory, dangerZone,
            published: publishedSwitch.checkbox, halal: halalSwitch.checkbox, halalRow: halalSwitch.row""",
    "editor owner references",
)
products = replace_once(
    products,
    """        renderMedia();
        renderVariants(false);
        deleteButton.hidden = !product;
        editorTone('', '');
        editor.hidden = false;
        editor.setAttribute('aria-hidden', 'false');
        requestAnimationFrame(() => editor.classList.add('is-open'));
        haptic();""",
    """        renderMedia();
        renderVariants(false);
        deleteButton.hidden = !product;
        editorFields.dangerZone.hidden = !product;
        editorTone('', '');
        editorState.baseline = editorFingerprint();
        editor.hidden = false;
        editor.setAttribute('aria-hidden', 'false');
        requestAnimationFrame(() => editor.classList.add('is-open'));
        document.dispatchEvent(new CustomEvent('nevo:seller-product-editor-open'));
        haptic();""",
    "editor baseline and owner event",
)
products = replace_once(
    products,
    """    async function closeEditor(options) {
        if (!editor || editor.hidden) return;
        const keepUploaded = Boolean(options && options.keepUploaded);
        editor.classList.remove('is-open');
        editor.setAttribute('aria-hidden', 'true');
        if (!keepUploaded) await cleanupUnsavedUploads();
        setTimeout(() => { editor.hidden = true; }, 210);
        editorState = null;
    }""",
    """    async function closeEditor(options) {
        if (!editor || editor.hidden) return;
        const keepUploaded = Boolean(options && options.keepUploaded);
        hideDiscardOverlay();
        clearValidation();
        editor.classList.remove('is-open');
        editor.setAttribute('aria-hidden', 'true');
        if (!keepUploaded) await cleanupUnsavedUploads();
        setTimeout(() => { editor.hidden = true; }, 210);
        editorState = null;
    }""",
    "editor close cleanup",
)

for needle in [
    "function productStockTotal(product)",
    "const minus = node('button', 'swe-stock-step', '−')",
    "function editorFingerprint()",
    "function requestCloseEditor()",
    "Есть несохранённые изменения",
    "dangerZone.classList.add('swp-danger-zone')",
    "document.dispatchEvent(new CustomEvent('nevo:seller-product-editor-open'))",
]:
    must(products, needle, "products consolidated owner")
write(products_path, products)

# -----------------------------------------------------------------------------
# Product CSS owner: radius hierarchy, stock, steppers, small right X, validation.
# -----------------------------------------------------------------------------
products_css_path = "webapp/css/seller-workspace-products.css"
products_css = read(products_css_path)
products_css += r"""

/* Stage 16.2I.1 — canonical product-owner presentation. */
#sellerWorkspacePage,
.swp-editor-sheet {
    --sw-radius-group: 20px;
    --sw-radius-card: 24px;
    --sw-radius-control: 16px;
    --sw-radius-action: 18px;
}
.swp-editor-sheet .swp-section { border-radius: var(--sw-radius-group) !important; }
.swp-editor-sheet .swp-input,
.swp-editor-sheet .swp-select,
.swp-editor-sheet .swp-textarea,
.swp-editor-sheet .swp-upload-button,
.swp-editor-sheet .swp-ai-button,
.swp-editor-sheet .swp-secondary-button { border-radius: var(--sw-radius-control) !important; }
.swp-editor-sheet .swp-media-item { border-radius: var(--sw-radius-control) !important; }

#sellerWorkspacePage .swp-product-stock {
    display: block;
    margin-top: 3px;
    color: var(--text-secondary, #8e8e93);
    font-size: 12px;
    line-height: 1.25;
    font-weight: 500;
}
#sellerWorkspacePage .swp-product-stock.is-low { color: #ff9500 !important; }
#sellerWorkspacePage .swp-product-stock.is-empty { color: #ff3b30 !important; }

.swp-editor-sheet .swp-variant-row {
    grid-template-columns: minmax(0, 1fr) 42px 56px 42px;
    gap: 8px;
}
.swp-editor-sheet .swe-stock-step {
    width: 42px;
    min-width: 42px;
    height: 42px;
    padding: 0;
    display: grid;
    place-items: center;
    border: 0;
    border-radius: var(--sw-radius-control);
    background: color-mix(in srgb, var(--surface, #fff) 86%, var(--bg, #f2f2f7));
    color: var(--text, #111);
    font-size: 23px;
    line-height: 1;
}
.swp-editor-sheet .swe-stock-input {
    width: 56px;
    min-width: 56px;
    height: 42px;
    padding-inline: 4px;
    border-radius: var(--sw-radius-control) !important;
    text-align: center !important;
}

.swp-editor-sheet .swp-editor-header {
    position: relative;
    padding-right: 58px !important;
}
.swp-editor-sheet .swp-editor-close {
    position: absolute !important;
    right: 14px !important;
    top: 50% !important;
    transform: translateY(-50%) !important;
    width: 32px !important;
    min-width: 32px !important;
    height: 32px !important;
    min-height: 32px !important;
    margin: 0 !important;
    padding: 0 !important;
    border: 0 !important;
    border-radius: 50% !important;
    color: transparent !important;
    font-size: 0 !important;
    line-height: 0 !important;
    overflow: hidden !important;
}
.swp-editor-sheet .swp-editor-close::before,
.swp-editor-sheet .swp-editor-close::after {
    content: '';
    position: absolute;
    left: 50%;
    top: 50%;
    width: 13px;
    height: 1.7px;
    border-radius: 999px;
    background: var(--text, #202124);
    transform: translate(-50%, -50%) rotate(45deg);
    pointer-events: none;
}
.swp-editor-sheet .swp-editor-close::after { transform: translate(-50%, -50%) rotate(-45deg); }

.swp-editor-sheet .swp-invalid {
    outline: 2px solid color-mix(in srgb, #ff3b30 52%, transparent) !important;
    outline-offset: 2px;
    border-radius: var(--sw-radius-control) !important;
}
.swp-editor-sheet .swp-editor-status[data-tone="error"] {
    min-height: 36px;
    display: flex;
    align-items: center;
    padding: 8px 11px;
    border-radius: var(--sw-radius-control);
    background: color-mix(in srgb, #ff3b30 8%, transparent);
}
.swp-editor-sheet .swp-danger-zone {
    background: color-mix(in srgb, #ff3b30 5%, var(--surface, #fff)) !important;
}
.swp-editor-sheet .swp-danger-copy {
    margin: 0 0 12px;
    color: var(--text-secondary, #8e8e93);
    font-size: 13px;
    line-height: 1.4;
}
.swp-editor-sheet .swp-danger-zone .swp-delete-button {
    width: 100%;
    min-height: 46px;
    border: 0 !important;
    border-radius: var(--sw-radius-action) !important;
    background: color-mix(in srgb, #ff3b30 10%, transparent) !important;
    color: #ff3b30 !important;
    font-size: 15px;
    font-weight: 600;
}
.swp-editor-sheet .swp-editor-footer { grid-template-columns: 1fr !important; }
.swp-editor-sheet .swp-save-button { border-radius: var(--sw-radius-action) !important; }

.swp-discard-overlay {
    position: fixed;
    inset: 0;
    z-index: 520;
    display: flex;
    align-items: flex-end;
    justify-content: center;
    padding: 16px 12px calc(16px + env(safe-area-inset-bottom));
    background: rgba(0, 0, 0, .34);
    opacity: 0;
    pointer-events: none;
    transition: opacity .18s ease;
}
.swp-discard-overlay[hidden] { display: none !important; }
.swp-discard-overlay.is-open { opacity: 1; pointer-events: auto; }
.swp-discard-sheet {
    width: min(100%, 520px);
    padding: 18px 16px 14px;
    border-radius: var(--sw-radius-card);
    background: var(--nv-surface, var(--surface, #fff));
    color: var(--nv-text, var(--text, #111));
    box-shadow: 0 22px 70px rgba(0, 0, 0, .22);
    transform: translateY(12px);
    transition: transform .18s ease;
}
.swp-discard-overlay.is-open .swp-discard-sheet { transform: translateY(0); }
.swp-discard-sheet h3 { margin: 0; font-size: 19px; line-height: 1.2; font-weight: 700; }
.swp-discard-sheet p { margin: 7px 0 16px; color: var(--nv-text-secondary, #8e8e93); font-size: 14px; line-height: 1.4; }
.swp-discard-actions { display: grid; gap: 8px; }
.swp-discard-actions button { min-height: 48px; border: 0; border-radius: var(--sw-radius-action); font-size: 16px; font-weight: 600; }
.swp-discard-keep { background: var(--nv-accent, #007aff); color: #fff; }
.swp-discard-close { background: color-mix(in srgb, #ff3b30 9%, transparent); color: #ff3b30; }
"""
write(products_css_path, products_css)

# -----------------------------------------------------------------------------
# Polish runtime becomes event-driven and presentation-only: no observers/timers/stock.
# -----------------------------------------------------------------------------
polish_path = "webapp/js/seller-workspace-polish.js"
polish = r"""/* Stage 16.2I.1 — editor presentation helpers owned by explicit product-editor events. */
(function () {
  'use strict';

  const BUILD = '16.2I.1';

  function qs(sel, host) { return (host || document).querySelector(sel); }
  function qsa(sel, host) { return Array.from((host || document).querySelectorAll(sel)); }
  function node(tag, cls, text) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = String(text);
    return el;
  }
  function haptic() {
    try {
      const h = window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback;
      if (h && typeof h.selectionChanged === 'function') h.selectionChanged();
    } catch (_) {}
  }
  function cleanList(value) {
    const seen = new Set();
    return String(value || '').split(',').map(v => v.trim()).filter(v => {
      const key = v.toLowerCase();
      if (!v || seen.has(key)) return false;
      seen.add(key);
      return true;
    });
  }
  function fieldByLabel(sheet, startsWith) {
    return qsa('.swp-field', sheet).find(field => {
      const label = qs(':scope > span', field);
      return label && String(label.textContent || '').trim().startsWith(startsWith);
    }) || null;
  }
  function chip(text, onRemove) {
    const button = node('button', 'swe-chip', text);
    button.type = 'button';
    button.addEventListener('click', () => { haptic(); onRemove(); });
    button.setAttribute('aria-label', 'Удалить ' + text);
    return button;
  }
  function renderChipEditor(host, input, rebuild, kind) {
    const values = cleanList(input.value);
    host.replaceChildren();
    const selected = node('div', 'swe-selected-chips');
    values.forEach(value => selected.appendChild(chip(value, () => {
      input.value = cleanList(input.value).filter(item => item !== value).join(',');
      input.dispatchEvent(new Event('input', { bubbles: true }));
      rebuild.click();
      renderChipEditor(host, input, rebuild, kind);
    })));
    if (!values.length) selected.appendChild(node('span', 'swe-empty-chip-hint', kind === 'size' ? 'Размеры пока не добавлены' : 'Цвета пока не добавлены'));

    const addRow = node('div', 'swe-chip-add-row');
    const entry = node('input', 'swe-chip-input');
    entry.type = 'text';
    entry.placeholder = kind === 'size' ? 'Добавить размер' : 'Добавить цвет';
    entry.autocomplete = 'off';
    const add = node('button', 'swe-chip-add', 'Добавить');
    add.type = 'button';
    const commit = () => {
      const value = String(entry.value || '').trim();
      if (!value) return;
      const next = cleanList(input.value);
      if (!next.some(item => item.toLowerCase() === value.toLowerCase())) next.push(value);
      input.value = next.join(',');
      input.dispatchEvent(new Event('input', { bubbles: true }));
      entry.value = '';
      rebuild.click();
      renderChipEditor(host, input, rebuild, kind);
      haptic();
    };
    add.addEventListener('click', commit);
    entry.addEventListener('keydown', event => {
      if (event.key === 'Enter' || event.key === ',') {
        event.preventDefault();
        commit();
      }
    });
    addRow.append(entry, add);
    host.append(selected, addRow);

    const presets = node('div', 'swe-presets');
    const rows = kind === 'size'
      ? [['XS–XXL', ['XS','S','M','L','XL','XXL']], ['36–44', ['36','37','38','39','40','41','42','43','44']], ['42–54', ['42','44','46','48','50','52','54']]]
      : [['Чёрный', ['Чёрный']], ['Белый', ['Белый']], ['Бежевый', ['Бежевый']], ['Коричневый', ['Коричневый']], ['Серый', ['Серый']], ['Синий', ['Синий']]];
    rows.forEach(([label, preset]) => {
      const button = node('button', 'swe-preset', label);
      button.type = 'button';
      button.addEventListener('click', () => {
        const next = cleanList(input.value);
        preset.forEach(value => { if (!next.includes(value)) next.push(value); });
        input.value = next.join(',');
        input.dispatchEvent(new Event('input', { bubbles: true }));
        rebuild.click();
        renderChipEditor(host, input, rebuild, kind);
        haptic();
      });
      presets.appendChild(button);
    });
    host.appendChild(presets);
  }
  function enhanceVariants(sheet) {
    const sizeField = fieldByLabel(sheet, 'Размеры через запятую');
    const colorField = fieldByLabel(sheet, 'Цвета через запятую');
    const rebuild = qsa('button', sheet).find(button => String(button.textContent || '').includes('Перестроить варианты'));
    if (!sizeField || !colorField || !rebuild) return;
    const sizes = qs('input', sizeField);
    const colors = qs('input', colorField);
    if (!sizes || !colors) return;

    let shell = qs('[data-swe-variant-editor]', sheet);
    if (!shell) {
      shell = node('div', 'swe-variant-editor');
      shell.dataset.sweVariantEditor = BUILD;
      const sizeBlock = node('div', 'swe-variant-block');
      sizeBlock.appendChild(node('div', 'swe-field-title', 'Размеры'));
      const sizeHost = node('div', 'swe-chip-host');
      sizeHost.dataset.sweSizes = '1';
      sizeBlock.appendChild(sizeHost);
      const colorBlock = node('div', 'swe-variant-block');
      colorBlock.appendChild(node('div', 'swe-field-title', 'Цвета'));
      const colorHost = node('div', 'swe-chip-host');
      colorHost.dataset.sweColors = '1';
      colorBlock.appendChild(colorHost);
      sizeField.parentElement.insertBefore(shell, sizeField);
      shell.append(sizeBlock, colorBlock);
      sizeField.classList.add('swe-source-field');
      colorField.classList.add('swe-source-field');
      rebuild.classList.add('swe-source-field');
    }
    renderChipEditor(qs('[data-swe-sizes]', shell), sizes, rebuild, 'size');
    renderChipEditor(qs('[data-swe-colors]', shell), colors, rebuild, 'color');
  }
  function parseSpecs(value) {
    const result = { material: '', country: '', extra: '' };
    const extras = [];
    String(value || '').split(/\n+/).forEach(line => {
      const index = line.indexOf(':');
      if (index < 0) {
        if (line.trim()) extras.push(line.trim());
        return;
      }
      const key = line.slice(0, index).trim().toLowerCase();
      const val = line.slice(index + 1).trim();
      if (key === 'материал') result.material = val;
      else if (key === 'страна') result.country = val;
      else extras.push(line.trim());
    });
    result.extra = extras.join(' · ');
    return result;
  }
  function refreshCharacteristics(sheet) {
    const textarea = qs('textarea[data-swe-structured]', sheet);
    if (!textarea) return;
    const parsed = parseSpecs(textarea.value);
    const material = qs('[data-swe-characteristic="material"]', sheet);
    const country = qs('[data-swe-characteristic="country"]', sheet);
    const extra = qs('[data-swe-characteristic="extra"]', sheet);
    if (material) material.value = parsed.material;
    if (country) country.value = parsed.country;
    if (extra) extra.value = parsed.extra;
  }
  function enhanceCharacteristics(sheet) {
    const textarea = qsa('textarea', sheet).find(item => String(item.placeholder || '').includes('Материал: Хлопок'));
    if (!textarea) return;
    if (textarea.dataset.sweStructured === BUILD) {
      refreshCharacteristics(sheet);
      return;
    }
    textarea.dataset.sweStructured = BUILD;
    const parsed = parseSpecs(textarea.value);
    const shell = node('div', 'swe-characteristics');
    const make = (key, label, value, placeholder) => {
      const wrap = node('label', 'swe-characteristic-row');
      wrap.appendChild(node('span', '', label));
      const input = node('input', 'swe-characteristic-input');
      input.type = 'text';
      input.value = value || '';
      input.placeholder = placeholder || '';
      input.dataset.sweCharacteristic = key;
      wrap.appendChild(input);
      return { wrap, input };
    };
    const material = make('material', 'Материал', parsed.material, 'Хлопок');
    const country = make('country', 'Страна', parsed.country, 'Россия');
    const extra = make('extra', 'Дополнительно', parsed.extra, 'Состав или особенности');
    const sync = () => {
      const lines = [];
      if (material.input.value.trim()) lines.push('Материал: ' + material.input.value.trim());
      if (country.input.value.trim()) lines.push('Страна: ' + country.input.value.trim());
      if (extra.input.value.trim()) lines.push(extra.input.value.trim());
      textarea.value = lines.join('\n');
      textarea.dispatchEvent(new Event('input', { bubbles: true }));
    };
    [material.input, country.input, extra.input].forEach(input => input.addEventListener('input', sync));
    textarea.classList.add('swe-source-field');
    textarea.parentElement.insertBefore(shell, textarea);
    shell.append(material.wrap, country.wrap, extra.wrap);
  }
  function refreshEditor(sheet) {
    if (!sheet) return;
    enhanceVariants(sheet);
    enhanceCharacteristics(sheet);
  }
  function mountEditor() {
    const sheet = qs('.swp-editor-sheet');
    if (!sheet) return;
    sheet.dataset.sweMounted = BUILD;
    refreshEditor(sheet);
  }
  function loadCss() {
    if (qs('link[data-nevo-seller-polish]')) return;
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = './css/seller-workspace-polish.css?v=16.2I.1';
    link.dataset.nevoSellerPolish = BUILD;
    document.head.appendChild(link);
  }
  function install() {
    const root = document.getElementById('sellerWorkspacePage');
    if (!root) return false;
    document.body.classList.add('nevo-seller-polish-ready');
    loadCss();
    document.addEventListener('nevo:seller-product-editor-open', () => window.requestAnimationFrame(mountEditor));
    mountEditor();
    return true;
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', install, { once: true });
  else install();
})();
"""
write(polish_path, polish)

# -----------------------------------------------------------------------------
# Profile owner: exactly one subscription DOM and direct position above settings.
# -----------------------------------------------------------------------------
profile_path = "webapp/js/seller-workspace-profile.js"
profile = read(profile_path)
profile = replace_once(profile, "    const BUILD = '16.2.0';", "    const BUILD = '16.2I.1';", "profile build")
profile = profile.replace("Откройте NEVO через Telegram", "Откройте DZ через Telegram")
profile = profile.replace("Магазин NEVO", "Магазин DZ")
profile = replace_once(
    profile,
    "    let sellerState = null;\n    let subscriptionState = null;",
    "    let sellerState = null;\n    let subscriptionState = null;\n    let selectedSubscriptionPlan = '';\n    let selectedSubscriptionPeriod = 'monthly';",
    "subscription owner state",
)
profile = replace_once(
    profile,
    """    async function buyOffer(offer, button) {
        button.disabled = true;
        const old = button.textContent;
        button.textContent = 'Создаём счёт…';
        try {
            const data = await post('/subscription-invoice', {
                plan: offer.plan,
                billing_period: offer.period,
                terms_accepted: true
            }, 15000);
            if (!data.invoice_url) throw new Error('Ссылка на оплату не получена');
            const status = await openInvoice(data.invoice_url);
            if (status === 'paid') {
                haptic('success');
                toast('Платёж получен');
                await loadSeller();
                await loadSubscription();
                renderIdentity();
            }
        } catch (error) {
            haptic('error');
            toast(error.message || 'Не удалось открыть оплату');
        } finally {
            button.disabled = false;
            button.textContent = old;
        }
    }""",
    """    function offerFor(plan, period) {
        return OFFERS.find(offer => offer.plan === plan && offer.period === period) || null;
    }

    async function buyOffer(offer, button) {
        if (!offer || !button || button.disabled) return;
        button.disabled = true;
        const oldText = button.textContent;
        button.textContent = 'Открываем оплату…';
        try {
            const data = await post('/subscription-invoice', {
                plan: offer.plan,
                billing_period: offer.period,
                terms_accepted: true
            }, 15000);
            if (!data.invoice_url) throw new Error('Ссылка на оплату не получена');
            const status = await openInvoice(data.invoice_url);
            if (status === 'paid') {
                selectedSubscriptionPlan = '';
                haptic('success');
                toast('Платёж получен');
                await loadSeller();
                await loadSubscription();
                renderIdentity();
            }
        } catch (error) {
            haptic('error');
            toast(error.message || 'Не удалось открыть оплату');
        } finally {
            if (button.isConnected) {
                button.disabled = false;
                button.textContent = oldText;
            }
        }
    }""",
    "subscription invoice DOM safety",
)

plan_manager = """    function renderPlanManager(card, currentPlan) {
        const manager = node('section', 'swprofile-plan-manager');
        const head = node('div', 'swprofile-plan-manager-head');
        head.appendChild(node('h4', '', 'Сменить тариф'));
        head.appendChild(node('p', '', 'Выберите период и тариф. Оплата откроется только после подтверждения.'));
        manager.appendChild(head);

        const periodSwitch = node('div', 'swprofile-period-switch');
        [['monthly', 'Месяц'], ['yearly', 'Год']].forEach(([value, label]) => {
            const selected = selectedSubscriptionPeriod === value;
            const button = node('button', 'swprofile-period-button' + (selected ? ' is-selected' : ''), label);
            button.type = 'button';
            button.setAttribute('aria-pressed', selected ? 'true' : 'false');
            button.addEventListener('click', () => {
                selectedSubscriptionPeriod = value;
                renderSubscription();
                haptic();
            });
            periodSwitch.appendChild(button);
        });
        manager.appendChild(periodSwitch);

        const options = node('div', 'swprofile-plan-options');
        ['basic', 'pro'].forEach(plan => {
            const offer = offerFor(plan, selectedSubscriptionPeriod);
            if (!offer) return;
            const selected = selectedSubscriptionPlan === plan;
            const option = node('button', 'swprofile-plan-option' + (selected ? ' is-selected' : ''));
            option.type = 'button';
            option.setAttribute('aria-pressed', selected ? 'true' : 'false');
            const top = node('span', 'swprofile-plan-option-top');
            top.appendChild(node('strong', '', planLabel(plan)));
            if (currentPlan === plan) top.appendChild(node('span', 'swprofile-current-badge', 'Текущий'));
            option.appendChild(top);
            option.appendChild(node('span', 'swprofile-plan-price', `${offer.stars.toLocaleString('ru-RU')} Stars`));
            option.addEventListener('click', () => {
                selectedSubscriptionPlan = plan;
                renderSubscription();
                haptic();
            });
            options.appendChild(option);
        });
        manager.appendChild(options);

        const selectedOffer = offerFor(selectedSubscriptionPlan, selectedSubscriptionPeriod);
        const continueButton = node('button', 'swprofile-plan-continue', 'Продолжить');
        continueButton.type = 'button';
        continueButton.disabled = !selectedOffer;
        continueButton.addEventListener('click', () => buyOffer(selectedOffer, continueButton));
        manager.appendChild(continueButton);
        manager.appendChild(node('small', 'swprofile-plan-note', 'Сейчас оплата проходит через Telegram Stars. Способ оплаты можно заменить без изменения сценария выбора тарифа.'));
        card.appendChild(manager);
        card.appendChild(node('small', 'swprofile-terms', 'Продолжая оплату, продавец подтверждает согласие с условиями подписки DZ.'));
    }

"""
profile = replace_once(profile, "    function renderSubscription() {", plan_manager + "    function renderSubscription() {", "profile plan manager")
profile = replace_once(
    profile,
    """        const title = node('h4', '', 'Выбрать тариф');
        card.appendChild(title);
        const offers = node('div', 'swprofile-offers');
        OFFERS.forEach(offer => {
            const button = node('button', 'swprofile-offer');
            button.type = 'button';
            button.appendChild(node('strong', '', offer.label));
            button.appendChild(node('span', '', `${offer.stars.toLocaleString('ru-RU')} Stars`));
            button.addEventListener('click', () => buyOffer(offer, button));
            offers.appendChild(button);
        });
        card.appendChild(offers);
        card.appendChild(node('small', 'swprofile-terms', 'Продолжая оплату, продавец подтверждает согласие с условиями подписки NEVO.'));""",
    "        renderPlanManager(card, plan);",
    "remove legacy subscription DOM",
)
profile = replace_once(
    profile,
    """            panel.appendChild(identityCard());
            renderIdentity();
            panel.appendChild(settingsCard());
            panel.appendChild(subscriptionCard());
            await loadSubscription();""",
    """            panel.appendChild(identityCard());
            renderIdentity();
            panel.appendChild(subscriptionCard());
            panel.appendChild(settingsCard());
            await loadSubscription();""",
    "subscription direct position",
)
for needle in ["function renderPlanManager(card, currentPlan)", "swprofile-plan-continue", "условиями подписки DZ"]:
    must(profile, needle, "profile subscription owner")
must_not(profile, "const offers = node('div', 'swprofile-offers')", "legacy subscription DOM")
write(profile_path, profile)

# -----------------------------------------------------------------------------
# Profile CSS owner: remove dead legacy offer CSS and style one subscription DOM.
# -----------------------------------------------------------------------------
profile_css_path = "webapp/css/seller-workspace-profile.css"
profile_css = read(profile_css_path)
profile_css = profile_css.replace("#sellerWorkspacePage .swprofile-offer:disabled", "#sellerWorkspacePage .swprofile-plan-continue:disabled")
profile_css = sub_once(
    profile_css,
    r"\n#sellerWorkspacePage \.swprofile-offers \{.*?#sellerWorkspacePage \.swprofile-offer span \{.*?\n\}\n",
    "\n",
    "remove legacy offer CSS",
    re.S,
)
profile_css = profile_css.replace(",\n    #sellerWorkspacePage .swprofile-offers", "")
profile_css += r"""

/* Stage 16.2I.1 — profile owns one subscription surface and canonical radii. */
#sellerWorkspacePage {
    --sw-radius-group: 20px;
    --sw-radius-card: 24px;
    --sw-radius-control: 16px;
    --sw-radius-action: 18px;
}
#sellerWorkspacePage .swprofile-card,
#sellerWorkspacePage .swprofile-identity { border-radius: var(--sw-radius-group) !important; }
#sellerWorkspacePage .swprofile-input { border-radius: var(--sw-radius-control) !important; }
#sellerWorkspacePage .seller-workspace-primary-button,
#sellerWorkspacePage .seller-workspace-secondary-action { border-radius: var(--sw-radius-action) !important; }
#sellerWorkspacePage [data-swprofile-subscription] { margin-bottom: 14px !important; }
#sellerWorkspacePage [data-swprofile-subscription] > h3 {
    margin: 0 0 5px;
    font-size: 19px;
    line-height: 1.2;
    font-weight: 700;
}
#sellerWorkspacePage .swprofile-plan-summary {
    margin-top: 12px;
    min-height: 108px;
    padding: 16px;
    border: 0;
    border-radius: var(--sw-radius-card) !important;
    background: color-mix(in srgb, var(--accent) 8%, var(--surface));
}
#sellerWorkspacePage .swprofile-plan-summary span,
#sellerWorkspacePage .swprofile-plan-summary small { font-size: 14px; line-height: 1.35; font-weight: 400; }
#sellerWorkspacePage .swprofile-plan-summary strong { margin-top: 4px; font-size: 24px; line-height: 1.08; font-weight: 700; }
#sellerWorkspacePage .swprofile-plan-manager { margin-top: 18px; }
#sellerWorkspacePage .swprofile-plan-manager-head h4 { margin: 0; font-size: 18px; line-height: 1.2; font-weight: 650; }
#sellerWorkspacePage .swprofile-plan-manager-head p { margin: 5px 0 12px; color: var(--text-secondary); font-size: 14px; line-height: 1.4; }
#sellerWorkspacePage .swprofile-period-switch {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 3px;
    padding: 3px;
    border-radius: var(--sw-radius-control);
    background: rgba(118,118,128,.12);
}
#sellerWorkspacePage .swprofile-period-button {
    min-height: 40px;
    border: 0;
    border-radius: 13px;
    background: transparent;
    color: var(--text-secondary);
    font-size: 14px;
    font-weight: 500;
}
#sellerWorkspacePage .swprofile-period-button.is-selected {
    background: var(--surface);
    color: var(--text);
    font-weight: 600;
    box-shadow: 0 1px 3px rgba(0,0,0,.08);
}
#sellerWorkspacePage .swprofile-plan-options {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
    margin-top: 10px;
}
#sellerWorkspacePage .swprofile-plan-option {
    min-height: 100px;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    justify-content: space-between;
    gap: 10px;
    padding: 14px;
    border: 1.5px solid transparent;
    border-radius: var(--sw-radius-card);
    background: var(--surface);
    color: var(--text);
    text-align: left;
}
#sellerWorkspacePage .swprofile-plan-option.is-selected {
    border-color: var(--accent);
    background: color-mix(in srgb, var(--accent) 5%, var(--surface));
}
#sellerWorkspacePage .swprofile-plan-option-top { width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 7px; }
#sellerWorkspacePage .swprofile-plan-option strong { font-size: 17px; line-height: 1.2; font-weight: 650; }
#sellerWorkspacePage .swprofile-current-badge {
    padding: 4px 7px;
    border-radius: 999px;
    background: color-mix(in srgb, var(--accent) 10%, transparent);
    color: var(--accent);
    font-size: 11px;
    line-height: 1;
    font-weight: 600;
}
#sellerWorkspacePage .swprofile-plan-price { color: var(--accent); font-size: 18px; line-height: 1.15; font-weight: 700; }
#sellerWorkspacePage .swprofile-plan-continue {
    width: 100%;
    min-height: 50px;
    margin-top: 12px;
    border: 0;
    border-radius: var(--sw-radius-action);
    background: var(--accent);
    color: #fff;
    font-size: 16px;
    font-weight: 600;
}
#sellerWorkspacePage .swprofile-plan-continue:disabled { opacity: .42; }
#sellerWorkspacePage .swprofile-plan-note,
#sellerWorkspacePage [data-swprofile-subscription] .swprofile-terms {
    display: block;
    margin: 9px 3px 0;
    color: var(--text-secondary);
    font-size: 12px;
    line-height: 1.4;
}
@media (max-width: 360px) {
    #sellerWorkspacePage .swprofile-plan-options { grid-template-columns: 1fr; }
}
"""
write(profile_css_path, profile_css)

# -----------------------------------------------------------------------------
# Stage 16.2H: no subscription mover/second subscription styling; radii + analytics.
# -----------------------------------------------------------------------------
h_js_path = "webapp/js/stage16-2h-seller-ux.js"
h_js = read(h_js_path)
h_js = replace_once(h_js, "  const BUILD = '16.2H.0';", "  const BUILD = '16.2I.1';", "H build")
h_js = sub_once(h_js, r"\n  function moveSubscription\(profilePanel\) \{.*?\n  \}\n", "\n", "remove H subscription mover", re.S)
h_js = replace_once(h_js, "    moveSubscription(profile);\n    decoratePickupCity(profile);", "    decoratePickupCity(profile);", "remove H mover call")
write(h_js_path, h_js)

h_css_path = "webapp/css/stage16-2h-seller-ux.css"
h_css = read(h_css_path)
h_css = replace_once(h_css, "  --s2h-radius: 18px;\n  --s2h-radius-small: 14px;", "  --s2h-radius: var(--sw-radius-group, 20px);\n  --s2h-radius-small: var(--sw-radius-control, 16px);", "H radius tokens")
h_css = h_css.replace("border-radius: 12px !important;", "border-radius: var(--s2h-radius-small) !important;")
h_css = replace_once(h_css, "  border-radius: 16px !important;\n  background: var(--s2h-surface) !important;", "  border-radius: var(--sw-radius-card, 24px) !important;\n  background: var(--s2h-surface) !important;", "analytics standalone radius")
h_css = replace_once(h_css, "  color: var(--s2h-text) !important;\n  font-size: 23px !important;", "  color: var(--s2h-blue) !important;\n  font-size: 23px !important;", "analytics blue values")
h_css = sub_once(h_css, r"\n/\* 8\. Subscription:.*?(?=\n@media \(max-width: 360px\) \{)", "\n/* Subscription presentation is owned by seller-workspace-profile.css after Stage 16.2I.1. */\n", "remove H subscription CSS", re.S)
h_css = h_css.replace("  #sellerWorkspacePage .swprofile-offer {\n    min-height: 82px !important;\n    padding: 12px !important;\n  }\n", "")
write(h_css_path, h_css)

# -----------------------------------------------------------------------------
# Telegram visual owner: wider groups 20, standalone owner blocks can use 24.
# -----------------------------------------------------------------------------
telegram_css_path = "webapp/css/seller-workspace-telegram.css"
telegram_css = read(telegram_css_path)
telegram_css = replace_once(
    telegram_css,
    "    --sn-radius: var(--nv-radius-md, 12px);",
    "    --sw-radius-group: 20px;\n    --sw-radius-card: 24px;\n    --sw-radius-control: 16px;\n    --sw-radius-action: 18px;\n    --sn-radius: var(--sw-radius-group);",
    "telegram seller radius owner",
)
telegram_css = telegram_css.replace("border-radius: 10px !important;\n    background: var(--sn-soft) !important;", "border-radius: var(--sw-radius-control) !important;\n    background: var(--sn-soft) !important;", 1)
telegram_css = telegram_css.replace("border-radius: 8px !important;\n    background: var(--sn-soft) !important;", "border-radius: 12px !important;\n    background: var(--sn-soft) !important;")
write(telegram_css_path, telegram_css)

# -----------------------------------------------------------------------------
# Stage 16.2G loader: H remains, I sidecar is retired.
# -----------------------------------------------------------------------------
g_js_path = "webapp/js/stage16-2g-telegram-ui.js"
g_js = read(g_js_path)
g_js = g_js.replace("./js/stage16-2h-seller-ux.js?v=16.2H.0", "./js/stage16-2h-seller-ux.js?v=16.2I.1")
g_js = g_js.replace("dataset.nevoStage16_2hLoader = '16.2H.0'", "dataset.nevoStage16_2hLoader = '16.2I.1'")
g_js = sub_once(g_js, r"\n  function loadStage16_2i\(\) \{.*?\n  \}\n", "\n", "remove I sidecar loader", re.S)
g_js = g_js.replace("\n    loadStage16_2i();", "")
must_not(g_js, "stage16-2i-seller-ux", "retired I runtime loader")
write(g_js_path, g_js)

# -----------------------------------------------------------------------------
# Cache boundaries: Telegram WebView receives the consolidated owners.
# -----------------------------------------------------------------------------
api_client_path = "webapp/js/api-client.js"
api_client = read(api_client_path)
api_client = api_client.replace("seller-workspace-products.js?v=16.2.0", "seller-workspace-products.js?v=16.2I.1")
api_client = api_client.replace("dataset.nevoSellerProductsRuntime = '16.2.0'", "dataset.nevoSellerProductsRuntime = '16.2I.1'")
api_client = api_client.replace("seller-workspace-profile.js?v=16.2.0", "seller-workspace-profile.js?v=16.2I.1")
api_client = api_client.replace("dataset.nevoSellerProfileRuntime = '16.2.0'", "dataset.nevoSellerProfileRuntime = '16.2I.1'")
api_client = api_client.replace("seller-workspace-polish.js?v=16.2F.0", "seller-workspace-polish.js?v=16.2I.1")
api_client = api_client.replace("dataset.nevoSellerPolishRuntime = '16.2F.0'", "dataset.nevoSellerPolishRuntime = '16.2I.1'")
write(api_client_path, api_client)

config_path = "webapp/js/config.js"
config = read(config_path)
config = config.replace("stage16-2g-telegram-ui.js?v=16.2G.0", "stage16-2g-telegram-ui.js?v=16.2I.1")
config = config.replace("runtime.dataset.nevoStage16_2gUi = '16.2G.0'", "runtime.dataset.nevoStage16_2gUi = '16.2I.1'")
write(config_path, config)

index_path = "webapp/index.html"
index = read(index_path)
index = replace_once(index, '<script src="./js/config.js?v=3C.34.0"></script>', '<script src="./js/config.js?v=16.2I.1"></script>', "index config cache")
index = replace_once(index, '<script src="./js/api-client.js?v=3C.34.0"></script>', '<script src="./js/api-client.js?v=16.2I.1"></script>', "index api client cache")
write(index_path, index)

# -----------------------------------------------------------------------------
# Retire Stage 16.2I sidecar files after moving every responsibility to owners.
# -----------------------------------------------------------------------------
for retired in ["webapp/js/stage16-2i-seller-ux.js", "webapp/css/stage16-2i-seller-ux.css"]:
    target = ROOT / retired
    if not target.exists():
        raise RuntimeError(f"retired sidecar missing before consolidation: {retired}")
    target.unlink()

# -----------------------------------------------------------------------------
# Regression contracts: ownership changes, security/business contracts stay intact.
# -----------------------------------------------------------------------------
r2_path = "scripts/stage16_2_unified_seller_workspace_regression_check.js"
r2 = read(r2_path)
r2 = r2.replace("seller-workspace-products.js?v=16.2.0", "seller-workspace-products.js?v=16.2I.1")
r2 = r2.replace("seller-workspace-profile.js?v=16.2.0", "seller-workspace-profile.js?v=16.2I.1")
write(r2_path, r2)

r2d_path = "scripts/stage16_2d_telegram_native_seller_regression_check.js"
r2d = read(r2d_path)
r2d = r2d.replace("--sn-radius: var(--nv-radius-md, 12px)", "--sn-radius: var(--sw-radius-group)")
write(r2d_path, r2d)

r2e_path = "scripts/stage16_2e_seller_ux_polish_regression_check.js"
r2e = read(r2e_path)
r2e = replace_once(r2e, "const polish = read('webapp/js/seller-workspace-polish.js');\nconst css = read('webapp/css/seller-workspace-polish.css');", "const polish = read('webapp/js/seller-workspace-polish.js');\nconst products = read('webapp/js/seller-workspace-products.js');\nconst css = read('webapp/css/seller-workspace-polish.css');", "2E products owner read")
r2e = r2e.replace("seller-workspace-polish.js?v=16.2F.0", "seller-workspace-polish.js?v=16.2I.1")
r2e = r2e.replace("dataset.nevoSellerPolishRuntime = '16.2F.0'", "dataset.nevoSellerPolishRuntime = '16.2I.1'")
r2e = sub_once(
    r2e,
    r"assert\(\n  !polish\.includes\('editorObserver\.observe\(document\.body'\).*?'seller polish must avoid permanent document\.body observation and keep only editor-scoped observers'\n\);",
    """assert(
  !polish.includes('MutationObserver') &&
  !polish.includes('setInterval') &&
  !polish.includes('editorWaitTimer') &&
  polish.includes("document.addEventListener('nevo:seller-product-editor-open'") &&
  polish.includes('window.requestAnimationFrame(mountEditor)'),
  'seller polish must be event-driven without observers or recurring timers'
);""",
    "2E event-driven performance contract",
    re.S,
)
r2e = sub_once(
    r2e,
    r"assert\(\n  polish\.includes\('swe-selected-chips'\).*?'sizes/colors must keep chips, quick presets and fast stock steppers'\n\);",
    """assert(
  polish.includes('swe-selected-chips') &&
  polish.includes("['36–44'") &&
  polish.includes("['XS–XXL'") &&
  products.includes("const minus = node('button', 'swe-stock-step', '−')") &&
  products.includes("const plus = node('button', 'swe-stock-step', '+')"),
  'sizes/colors keep chips and presets while exact stock steppers belong to the product owner'
);""",
    "2E stock owner contract",
    re.S,
)
write(r2e_path, r2e)

r2f_path = "scripts/stage16_2f_telegram_only_hardening_regression_check.js"
r2f = read(r2f_path)
r2f = replace_once(r2f, "const polish = read('webapp/js/seller-workspace-polish.js');\nconst migration", "const polish = read('webapp/js/seller-workspace-polish.js');\nconst products = read('webapp/js/seller-workspace-products.js');\nconst migration", "2F products owner read")
r2f = r2f.replace("seller-workspace-polish.js?v=16.2F.0", "seller-workspace-polish.js?v=16.2I.1")
r2f = sub_once(
    r2f,
    r"assert\(\n  !polish\.includes\('rootObserver'\).*?'seller polish must retain editor UX without navigation or document\.body observers'\n\);",
    """assert(
  !polish.includes('rootObserver') &&
  !polish.includes('MutationObserver') &&
  !polish.includes('setInterval') &&
  !polish.includes('data-seller-workspace-view') &&
  !polish.includes("openSellerLink('dashboard')") &&
  polish.includes('swe-selected-chips') &&
  products.includes('swe-stock-step') &&
  polish.includes('swe-characteristics'),
  'seller polish retains editor presentation without navigation, observers or stock ownership'
);""",
    "2F event-driven polish contract",
    re.S,
)
write(r2f_path, r2f)

r2g_path = "scripts/stage16_2g_telegram_ui_polish_regression_check.js"
r2g = read(r2g_path)
r2g = r2g.replace("stage16-2g-telegram-ui.js?v=16.2G.0", "stage16-2g-telegram-ui.js?v=16.2I.1")
r2g = r2g.replace("dataset.nevoStage16_2gUi = '16.2G.0'", "runtime.dataset.nevoStage16_2gUi = '16.2I.1'")
write(r2g_path, r2g)

r2h_path = "scripts/stage16_2h_seller_ux_regression_check.js"
r2h = read(r2h_path)
r2h = replace_once(r2h, "const css = read('webapp/css/stage16-2h-seller-ux.css');", "const css = read('webapp/css/stage16-2h-seller-ux.css');\nconst profile = read('webapp/js/seller-workspace-profile.js');\nconst profileCss = read('webapp/css/seller-workspace-profile.css');", "2H owner reads")
r2h = r2h.replace("./js/stage16-2h-seller-ux.js?v=16.2H.0", "./js/stage16-2h-seller-ux.js?v=16.2I.1")
r2h = r2h.replace("const BUILD = '16.2H.0'", "const BUILD = '16.2I.1'")
r2h = replace_once(
    r2h,
    """// Profile corrections.
must(js, 'moveSubscription(profile)', 'subscription repositioning');
must(css, '.swprofile-identity .seller-workspace-secondary-action', 'larger share action');
must(css, '.swprofile-logo-row .seller-workspace-secondary-action', 'flat logo action');
must(css, '[data-swprofile-subscription]', 'subscription styling');""",
    """// Profile corrections. Subscription order is now owned directly by seller-workspace-profile.js.
mustNot(js, 'function moveSubscription(', 'duplicate subscription DOM mover');
const subscriptionIndex = profile.indexOf('panel.appendChild(subscriptionCard());');
const settingsIndex = profile.indexOf('panel.appendChild(settingsCard());');
if (subscriptionIndex < 0 || settingsIndex < 0 || subscriptionIndex > settingsIndex) {
  throw new Error('Subscription must render before settings');
}
must(css, '.swprofile-identity .seller-workspace-secondary-action', 'larger share action');
must(css, '.swprofile-logo-row .seller-workspace-secondary-action', 'flat logo action');
must(profileCss, '.swprofile-plan-manager', 'single-owner subscription styling');""",
    "2H subscription ownership contract",
)
write(r2h_path, r2h)

r2i_path = "scripts/stage16_2i_seller_ux_regression_check.js"
r2i = r"""const fs = require('fs');
function read(path) { return fs.readFileSync(path, 'utf8'); }
function assert(condition, message) {
  if (!condition) {
    console.error('STAGE_16_2I1_FAIL:', message);
    process.exitCode = 1;
  }
}
const products = read('webapp/js/seller-workspace-products.js');
const productsCss = read('webapp/css/seller-workspace-products.css');
const profile = read('webapp/js/seller-workspace-profile.js');
const profileCss = read('webapp/css/seller-workspace-profile.css');
const polish = read('webapp/js/seller-workspace-polish.js');
const hRuntime = read('webapp/js/stage16-2h-seller-ux.js');
const hCss = read('webapp/css/stage16-2h-seller-ux.css');
const loader = read('webapp/js/stage16-2g-telegram-ui.js');
const apiClient = read('webapp/js/api-client.js');
const config = read('webapp/js/config.js');
const marketplace = read('webapp/index.html');

assert(!fs.existsSync('webapp/js/stage16-2i-seller-ux.js') && !fs.existsSync('webapp/css/stage16-2i-seller-ux.css') && !loader.includes('stage16-2i-seller-ux'), 'Stage 16.2I sidecar must be retired');
assert(products.includes('function productStockTotal(product)') && products.includes('variantsByProduct.get(productId)') && products.includes('Нет в наличии') && products.includes('Осталось ${total}') && products.includes('Остаток ${total}'), 'stock must render from existing owner data');
assert(products.includes("const minus = node('button', 'swe-stock-step', '−')") && products.includes("const plus = node('button', 'swe-stock-step', '+')") && !polish.includes('variantObserver') && !polish.includes('enhanceStockRows'), 'stock steppers must belong to product owner');
assert(products.includes('function editorFingerprint()') && products.includes('function isEditorDirty()') && products.includes('Есть несохранённые изменения') && products.includes('Продолжить редактирование') && products.includes('Закрыть без сохранения'), 'unsaved changes must belong to product editor');
assert(products.includes('function showValidationError(error)') && products.includes("scrollIntoView({ behavior: 'smooth', block: 'center' })") && productsCss.includes('.swp-invalid'), 'validation must target the exact field');
assert(products.includes("dangerZone.classList.add('swp-danger-zone')") && products.includes("deleteButton = node('button', 'swp-delete-button', 'Удалить товар')") && products.includes('footer.appendChild(saveButton)'), 'delete must be separated from Save');
assert(productsCss.includes('.swp-editor-close::before') && productsCss.includes('width: 32px !important') && productsCss.includes('right: 14px !important'), 'close X must be small, geometric and right-aligned');
assert(profile.includes('function renderPlanManager(card, currentPlan)') && profile.includes("['monthly', 'Месяц']") && profile.includes("['yearly', 'Год']") && profile.includes('buyOffer(selectedOffer, continueButton)') && !profile.includes("const offers = node('div', 'swprofile-offers')"), 'subscription must have one owner DOM');
const subscriptionIndex = profile.indexOf('panel.appendChild(subscriptionCard());');
const settingsIndex = profile.indexOf('panel.appendChild(settingsCard());');
assert(subscriptionIndex >= 0 && settingsIndex >= 0 && subscriptionIndex < settingsIndex && !hRuntime.includes('function moveSubscription('), 'subscription order must be source-owned');
assert(profileCss.includes('--sw-radius-group: 20px') && profileCss.includes('--sw-radius-card: 24px') && productsCss.includes('--sw-radius-control: 16px') && hCss.includes('var(--sw-radius-card, 24px)'), 'radius hierarchy must be consolidated');
assert(hCss.includes('color: var(--s2h-blue) !important'), 'analytics values must remain blue');
assert(!polish.includes('MutationObserver') && !polish.includes('setInterval') && polish.includes("document.addEventListener('nevo:seller-product-editor-open'"), 'polish runtime must be event-driven');
assert(apiClient.includes('seller-workspace-products.js?v=16.2I.1') && apiClient.includes('seller-workspace-profile.js?v=16.2I.1') && apiClient.includes('seller-workspace-polish.js?v=16.2I.1') && config.includes('stage16-2g-telegram-ui.js?v=16.2I.1') && marketplace.includes('config.js?v=16.2I.1') && marketplace.includes('api-client.js?v=16.2I.1'), 'cache boundary must deliver consolidation');
assert(!/\bcreateClient\s*\(/.test(products) && !/\bsupabase\s*\.\s*from\s*\(/i.test(products) && !/\bcreateClient\s*\(/.test(profile), 'no browser Supabase authority');
if (!process.exitCode) {
  console.log('STAGE_16_2I_1_SELLER_UI_CONSOLIDATION_OK');
  console.log('stock=owner_rendered');
  console.log('stock_steppers=owner_rendered');
  console.log('editor=owner_safe');
  console.log('subscription=single_owner_dom');
  console.log('radius=20_24_16');
  console.log('sidecar=retired');
  console.log('polish=event_driven');
}
"""
write(r2i_path, r2i)

workflow_path = ".github/workflows/nevo-regression.yml"
workflow = read(workflow_path)
workflow = workflow.replace("          node --check webapp/js/stage16-2i-seller-ux.js\n", "")
workflow = workflow.replace("      - name: Stage 16.2I seller UX polish regression", "      - name: Stage 16.2I.1 seller UI consolidation regression")
write(workflow_path, workflow)

# -----------------------------------------------------------------------------
# Final static safety assertions before CI syntax/regressions run.
# -----------------------------------------------------------------------------
for path in [products_path, profile_path, polish_path, h_js_path, g_js_path, api_client_path]:
    source = read(path)
    if "createClient(" in source or re.search(r"\bsupabase\s*\.\s*from\s*\(", source, re.I):
        raise RuntimeError(f"browser Supabase authority introduced in {path}")

must(read(products_path), "variantsByProduct = variantMap", "exact SKU owner state")
must(read(products_path), "await post('/seller-product-variants')", "exact SKU trusted fetch")
must_not(read(g_js_path), "loadStage16_2i", "sidecar loader")
must_not(read(h_js_path), "moveSubscription", "subscription mover")
print("STAGE_16_2I_1_APPLY_OK")
print("changed_scope=frontend_owner_consolidation_only")
print("backend_sql_supabase=unchanged")
