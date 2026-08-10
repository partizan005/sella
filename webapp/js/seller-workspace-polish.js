/* Stage 16.2E — Seller UX polish. Presentation only; trusted API contracts stay unchanged. */
(function () {
  'use strict';

  const BUILD = '16.2E.1';
  const ROOT_ID = 'sellerWorkspacePage';
  let root = null;
  let editorObserver = null;
  let rootObserver = null;
  let variantObserver = null;
  let overlayObserver = null;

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
      h && h.selectionChanged && h.selectionChanged();
    } catch (_) {}
  }
  function cleanList(value) {
    const seen = new Set();
    return String(value || '').split(',').map(v => v.trim()).filter(v => {
      const k = v.toLowerCase();
      if (!v || seen.has(k)) return false;
      seen.add(k);
      return true;
    });
  }
  function fieldByLabel(sheet, startsWith) {
    return qsa('.swp-field', sheet).find(field => {
      const label = qs(':scope > span', field);
      return label && String(label.textContent || '').trim().startsWith(startsWith);
    }) || null;
  }

  function syncNativeDashboardAfterLegacyBack() {
    if (!root || root.dataset.sellerWorkspaceView !== 'dashboard') return;
    const home = qs('.sn-seller-home', root);
    const legacy = document.getElementById('profileSellerBlock');
    const homeVisible = home && !home.hidden;
    const legacyVisible = legacy && legacy.style.display !== 'none';
    if ((!homeVisible || legacyVisible) && typeof window.openSellerLink === 'function') {
      window.setTimeout(() => {
        const current = document.getElementById(ROOT_ID);
        if (current && current.dataset.sellerWorkspaceView === 'dashboard') {
          window.openSellerLink('dashboard');
        }
      }, 0);
    }
  }

  function installBackRepair() {
    if (!root || rootObserver) return;
    rootObserver = new MutationObserver(records => {
      if (records.some(r => r.type === 'attributes' && r.attributeName === 'data-seller-workspace-view')) {
        syncNativeDashboardAfterLegacyBack();
      }
    });
    rootObserver.observe(root, { attributes: true, attributeFilter: ['data-seller-workspace-view'] });
  }

  function chip(text, onRemove) {
    const b = node('button', 'swe-chip', text);
    b.type = 'button';
    b.addEventListener('click', () => { haptic(); onRemove(); });
    b.setAttribute('aria-label', 'Удалить ' + text);
    return b;
  }

  function renderChipEditor(host, input, rebuild, kind) {
    const values = cleanList(input.value);
    host.replaceChildren();
    const selected = node('div', 'swe-selected-chips');
    values.forEach(value => selected.appendChild(chip(value, () => {
      const next = cleanList(input.value).filter(v => v !== value);
      input.value = next.join(',');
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
      if (!next.some(v => v.toLowerCase() === value.toLowerCase())) next.push(value);
      input.value = next.join(',');
      input.dispatchEvent(new Event('input', { bubbles: true }));
      entry.value = '';
      rebuild.click();
      renderChipEditor(host, input, rebuild, kind);
      haptic();
    };
    add.addEventListener('click', commit);
    entry.addEventListener('keydown', e => {
      if (e.key === 'Enter' || e.key === ',') { e.preventDefault(); commit(); }
    });
    addRow.append(entry, add);
    host.append(selected, addRow);

    const presets = node('div', 'swe-presets');
    const presetRows = kind === 'size'
      ? [
          ['XS–XXL', ['XS','S','M','L','XL','XXL']],
          ['36–44', ['36','37','38','39','40','41','42','43','44']],
          ['42–54', ['42','44','46','48','50','52','54']]
        ]
      : [
          ['Чёрный', ['Чёрный']], ['Белый', ['Белый']], ['Бежевый', ['Бежевый']],
          ['Коричневый', ['Коричневый']], ['Серый', ['Серый']], ['Синий', ['Синий']]
        ];
    presetRows.forEach(([label, preset]) => {
      const b = node('button', 'swe-preset', label);
      b.type = 'button';
      b.addEventListener('click', () => {
        const next = cleanList(input.value);
        preset.forEach(v => { if (!next.includes(v)) next.push(v); });
        input.value = next.join(',');
        input.dispatchEvent(new Event('input', { bubbles: true }));
        rebuild.click();
        renderChipEditor(host, input, rebuild, kind);
        haptic();
      });
      presets.appendChild(b);
    });
    host.appendChild(presets);
  }

  function enhanceVariants(sheet) {
    const sizeField = fieldByLabel(sheet, 'Размеры через запятую');
    const colorField = fieldByLabel(sheet, 'Цвета через запятую');
    const rebuild = qsa('button', sheet).find(b => String(b.textContent || '').includes('Перестроить варианты'));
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

  function enhanceStockRows(sheet) {
    qsa('.swp-variant-row', sheet).forEach(row => {
      if (row.dataset.sweStockEnhanced === BUILD) return;
      const input = qs('input[type="number"]', row);
      if (!input) return;
      row.dataset.sweStockEnhanced = BUILD;
      const minus = node('button', 'swe-stock-step', '−');
      const plus = node('button', 'swe-stock-step', '+');
      minus.type = plus.type = 'button';
      const step = delta => {
        const current = Math.max(0, Number(input.value) || 0);
        input.value = String(Math.max(0, current + delta));
        input.dispatchEvent(new Event('input', { bubbles: true }));
        haptic();
      };
      minus.addEventListener('click', e => { e.preventDefault(); step(-1); });
      plus.addEventListener('click', e => { e.preventDefault(); step(1); });
      input.classList.add('swe-stock-input');
      input.before(minus);
      input.after(plus);
    });
  }

  function parseSpecs(value) {
    const result = { material: '', country: '', extra: '' };
    const extras = [];
    String(value || '').split(/\n+/).forEach(line => {
      const idx = line.indexOf(':');
      if (idx < 0) { if (line.trim()) extras.push(line.trim()); return; }
      const key = line.slice(0, idx).trim().toLowerCase();
      const val = line.slice(idx + 1).trim();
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
    const textarea = qsa('textarea', sheet).find(t => String(t.placeholder || '').includes('Материал: Хлопок'));
    if (!textarea) return;
    if (textarea.dataset.sweStructured === BUILD) { refreshCharacteristics(sheet); return; }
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
    [material.input, country.input, extra.input].forEach(i => i.addEventListener('input', sync));
    textarea.classList.add('swe-source-field');
    textarea.parentElement.insertBefore(shell, textarea);
    shell.append(material.wrap, country.wrap, extra.wrap);
  }

  function installVariantObserver(sheet) {
    if (variantObserver) variantObserver.disconnect();
    const host = qs('.swp-variant-grid', sheet);
    if (!host) return;
    variantObserver = new MutationObserver(() => enhanceStockRows(sheet));
    variantObserver.observe(host, { childList: true });
  }

  function refreshEditor(sheet) {
    enhanceVariants(sheet);
    enhanceStockRows(sheet);
    enhanceCharacteristics(sheet);
  }

  function installOverlayObserver(sheet) {
    if (overlayObserver) overlayObserver.disconnect();
    const overlay = sheet.closest('.swp-editor-overlay');
    if (!overlay) return;
    overlayObserver = new MutationObserver(records => {
      if (!records.some(r => r.type === 'attributes')) return;
      if (!overlay.hidden && overlay.getAttribute('aria-hidden') !== 'true') {
        window.requestAnimationFrame(() => refreshEditor(sheet));
      }
    });
    overlayObserver.observe(overlay, { attributes: true, attributeFilter: ['hidden', 'aria-hidden'] });
  }

  function mountEditorEnhancement(sheet) {
    if (!sheet || sheet.dataset.sweMounted === BUILD) return;
    sheet.dataset.sweMounted = BUILD;
    refreshEditor(sheet);
    installVariantObserver(sheet);
    installOverlayObserver(sheet);
  }

  function installEditorObserver() {
    if (editorObserver) return;
    editorObserver = new MutationObserver(() => {
      const sheet = qs('.swp-editor-sheet');
      if (sheet && sheet.dataset.sweMounted !== BUILD) mountEditorEnhancement(sheet);
    });
    editorObserver.observe(document.body, { childList: true, subtree: true });
    const existing = qs('.swp-editor-sheet');
    if (existing) mountEditorEnhancement(existing);
  }

  function loadCss() {
    if (qs('link[data-nevo-seller-polish]')) return;
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = './css/seller-workspace-polish.css?v=' + encodeURIComponent(BUILD);
    link.dataset.nevoSellerPolish = BUILD;
    document.head.appendChild(link);
  }

  function install() {
    root = document.getElementById(ROOT_ID);
    if (!root) return false;
    document.body.classList.add('nevo-seller-polish-ready');
    loadCss();
    installBackRepair();
    installEditorObserver();
    syncNativeDashboardAfterLegacyBack();
    return true;
  }

  let tries = 0;
  const timer = window.setInterval(() => {
    tries += 1;
    if (install() || tries > 80) window.clearInterval(timer);
  }, 100);
})();
