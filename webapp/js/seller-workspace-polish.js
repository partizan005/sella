/* Stage 16.2I.1 — editor presentation helpers owned by explicit product-editor events.
 * UI-6 adds keyboard-safe viewport handling without taking product/save authority.
 */
(function () {
  'use strict';

  const BUILD = '16.2I.1';
  const KEYBOARD_BUILD = 'UI6.0';
  let keyboardFrame = 0;
  let keyboardTimer = 0;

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

  function activeEditorShell() {
    const overlay = qs('.swp-editor-overlay');
    if (!overlay || overlay.hidden || overlay.getAttribute('aria-hidden') === 'true') return null;
    const sheet = qs('.swp-editor-sheet', overlay);
    return sheet ? { overlay, sheet } : null;
  }

  function keyboardOffset() {
    const viewport = window.visualViewport;
    if (!viewport) return 0;
    const rootHeight = document.documentElement ? Number(document.documentElement.clientHeight || 0) : 0;
    const layoutHeight = Math.max(rootHeight, Number(window.innerHeight || 0));
    const visibleBottom = Number(viewport.height || 0) + Number(viewport.offsetTop || 0);
    const offset = Math.max(0, layoutHeight - visibleBottom);
    return offset >= 80 ? Math.round(offset) : 0;
  }

  function ensureFocusedControlVisible(sheet) {
    const active = document.activeElement;
    if (!active || !sheet.contains(active) || !active.matches('input, textarea, select, [contenteditable="true"]')) return;
    const viewport = window.visualViewport;
    const footer = qs('.swp-editor-footer', sheet);
    const rect = active.getBoundingClientRect();
    const viewportTop = Number(viewport && viewport.offsetTop || 0) + 12;
    const viewportHeight = Number(viewport && viewport.height || window.innerHeight || 0);
    const footerHeight = footer ? footer.getBoundingClientRect().height : 0;
    const viewportBottom = viewportTop + viewportHeight - footerHeight - 12;
    if (rect.top < viewportTop || rect.bottom > viewportBottom) {
      active.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }

  function syncKeyboardSafety() {
    keyboardFrame = 0;
    const current = activeEditorShell();
    if (!current) return;
    const offset = keyboardOffset();
    current.overlay.style.setProperty('--dz-seller-keyboard-offset', `${offset}px`);
    current.overlay.dataset.dzKeyboardOpen = offset > 0 ? 'true' : 'false';
    if (offset > 0) ensureFocusedControlVisible(current.sheet);
  }

  function scheduleKeyboardSafety() {
    if (keyboardFrame) return;
    keyboardFrame = window.requestAnimationFrame(syncKeyboardSafety);
  }

  function settleKeyboardSafety() {
    scheduleKeyboardSafety();
    window.clearTimeout(keyboardTimer);
    keyboardTimer = window.setTimeout(syncKeyboardSafety, 90);
  }

  function releaseFocusedControlBeforeSave(event) {
    const target = event.target && event.target.closest ? event.target.closest('.swp-save-button') : null;
    if (!target) return;
    const current = activeEditorShell();
    if (!current || !current.sheet.contains(target)) return;
    const active = document.activeElement;
    if (!active || !current.sheet.contains(active)) return;
    if (active.matches('input, textarea, select, [contenteditable="true"]') && typeof active.blur === 'function') {
      active.blur();
      scheduleKeyboardSafety();
    }
  }

  function installKeyboardSafety() {
    document.documentElement.dataset.dzSellerKeyboardSafety = KEYBOARD_BUILD;
    const viewport = window.visualViewport;
    if (viewport && typeof viewport.addEventListener === 'function') {
      viewport.addEventListener('resize', settleKeyboardSafety, { passive: true });
      viewport.addEventListener('scroll', settleKeyboardSafety, { passive: true });
    }
    document.addEventListener('focusin', event => {
      if (event.target && event.target.closest && event.target.closest('.swp-editor-sheet')) settleKeyboardSafety();
    });
    document.addEventListener('focusout', event => {
      if (event.target && event.target.closest && event.target.closest('.swp-editor-sheet')) settleKeyboardSafety();
    });
    document.addEventListener('pointerdown', releaseFocusedControlBeforeSave, true);
    scheduleKeyboardSafety();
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
    document.addEventListener('nevo:seller-product-editor-open', settleKeyboardSafety);
    installKeyboardSafety();
    mountEditor();
    return true;
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', install, { once: true });
  else install();
})();
