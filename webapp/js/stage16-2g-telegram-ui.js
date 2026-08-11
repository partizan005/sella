/* Stage 16.2G — interaction polish for Telegram-native UI.
 * No data authority, no MutationObserver, no recurring timers.
 */
(function () {
  'use strict';

  const BUILD = '16.2G.0';
  const BOT_USERNAME = 'dz_app_bot';
  const SIZE_CHOICES = Object.freeze([
    'XS','S','M','L','XL','XXL',
    '36','37','38','39','40','41','42','43','44','45','46','48','50','52','54'
  ]);
  const COLOR_CHOICES = Object.freeze([
    ['Чёрный', '#111111'],
    ['Белый', '#ffffff'],
    ['Бежевый', '#d8c4a8'],
    ['Коричневый', '#795548'],
    ['Серый', '#8e8e93'],
    ['Синий', '#3478f6'],
    ['Голубой', '#64b5f6'],
    ['Зелёный', '#34c759'],
    ['Красный', '#ff3b30'],
    ['Розовый', '#ff6b9e']
  ]);

  function clean(value, max) {
    return String(value == null ? '' : value)
      .replace(/[\u0000-\u001f\u007f]+/g, ' ')
      .replace(/\s+/g, ' ')
      .trim()
      .slice(0, max || 200);
  }

  function haptic() {
    try {
      const feedback = window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback;
      if (feedback && typeof feedback.selectionChanged === 'function') feedback.selectionChanged();
    } catch (_) {}
  }

  function toast(message) {
    if (typeof window.showToast === 'function') window.showToast(message);
  }

  function telegramMiniAppUrl(slug) {
    const base = `https://t.me/${BOT_USERNAME}`;
    const value = clean(slug, 100).toLowerCase();
    return value ? `${base}?startapp=${encodeURIComponent(`shop_${value}`)}` : base;
  }

  function telegramShareUrl(url, title) {
    return `https://t.me/share/url?url=${encodeURIComponent(url)}&text=${encodeURIComponent(title)}`;
  }

  function shareShopInsideTelegram() {
    const seller = window._currentSellerProfile || null;
    const slug = seller && seller.slug ? String(seller.slug) : '';
    if (!slug) {
      toast('Ссылка магазина пока недоступна');
      return;
    }
    const app = window.Telegram && window.Telegram.WebApp;
    if (!app || typeof app.openTelegramLink !== 'function') {
      toast('Поделиться можно только внутри Telegram');
      return;
    }
    const title = clean(seller.shop_name, 100) || 'Магазин DZ';
    app.openTelegramLink(telegramShareUrl(telegramMiniAppUrl(slug), title));
    haptic();
  }

  function list(value) {
    const seen = new Set();
    return String(value || '').split(',').map(item => item.trim()).filter(item => {
      const key = item.toLowerCase();
      if (!item || seen.has(key)) return false;
      seen.add(key);
      return true;
    });
  }

  function findSourceInput(sheet, labelStart) {
    const fields = Array.from(sheet.querySelectorAll('.swp-field.swe-source-field'));
    for (const field of fields) {
      const label = field.querySelector(':scope > span');
      if (!label || !String(label.textContent || '').trim().startsWith(labelStart)) continue;
      return field.querySelector('input');
    }
    return null;
  }

  function findRebuildButton(sheet) {
    return Array.from(sheet.querySelectorAll('button')).find(button =>
      String(button.textContent || '').includes('Перестроить варианты')
    ) || null;
  }

  function commitChoice(input, rebuild, value) {
    if (!input || !rebuild) return;
    const values = list(input.value);
    const key = String(value).toLowerCase();
    const exists = values.some(item => item.toLowerCase() === key);
    const next = exists
      ? values.filter(item => item.toLowerCase() !== key)
      : values.concat(String(value));
    input.value = next.join(',');
    input.dispatchEvent(new Event('input', { bubbles: true }));
    rebuild.click();
    haptic();
  }

  function syncChoiceState(host, input) {
    if (!host || !input) return;
    const selected = new Set(list(input.value).map(value => value.toLowerCase()));
    host.querySelectorAll('[data-s2g-choice]').forEach(button => {
      const active = selected.has(String(button.dataset.s2gChoice || '').toLowerCase());
      button.classList.toggle('is-selected', active);
      button.setAttribute('aria-pressed', String(active));
    });
  }

  function choiceButton(value, color, input, rebuild, host) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 's2g-fast-choice';
    button.dataset.s2gChoice = value;
    button.setAttribute('aria-pressed', 'false');
    if (color) {
      const dot = document.createElement('span');
      dot.className = 's2g-color-dot';
      dot.style.setProperty('--s2g-color', color);
      button.appendChild(dot);
    }
    const text = document.createElement('span');
    text.textContent = value;
    button.appendChild(text);
    button.addEventListener('click', event => {
      event.preventDefault();
      commitChoice(input, rebuild, value);
      syncChoiceState(host, input);
      window.setTimeout(() => syncChoiceState(host, input), 0);
    });
    return button;
  }

  function installFastSelector(block, kind, input, rebuild) {
    if (!block || !input || !rebuild) return;
    let host = block.querySelector(`[data-s2g-fast-${kind}]`);
    if (!host) {
      host = document.createElement('div');
      host.className = 's2g-fast-select';
      host.dataset[`s2gFast${kind === 'size' ? 'Size' : 'Color'}`] = BUILD;

      const label = document.createElement('div');
      label.className = 's2g-fast-select-label';
      label.textContent = kind === 'size'
        ? 'Быстрый выбор — нажмите размер, чтобы добавить или убрать'
        : 'Популярные цвета — нажмите, чтобы добавить или убрать';
      const row = document.createElement('div');
      row.className = 's2g-fast-select-row';

      if (kind === 'size') {
        SIZE_CHOICES.forEach(value => row.appendChild(choiceButton(value, '', input, rebuild, host)));
      } else {
        COLOR_CHOICES.forEach(([value, color]) => row.appendChild(choiceButton(value, color, input, rebuild, host)));
      }
      host.append(label, row);
      block.appendChild(host);
    }
    syncChoiceState(host, input);
  }

  function ensureStockHeading(sheet) {
    const grid = sheet && sheet.querySelector('.swp-variant-grid');
    if (!grid || grid.previousElementSibling && grid.previousElementSibling.classList.contains('s2g-stock-help')) return;
    const title = document.createElement('div');
    title.className = 's2g-stock-heading';
    title.textContent = 'Остатки по вариантам';
    const help = document.createElement('div');
    help.className = 's2g-stock-help';
    help.textContent = 'Меняйте количество сразу кнопками − и +.';
    grid.before(title, help);
  }

  function decorateEditor() {
    const sheet = document.querySelector('.swp-editor-sheet');
    if (!sheet) return;
    const rebuild = findRebuildButton(sheet);
    if (!rebuild) return;

    const sizeInput = findSourceInput(sheet, 'Размеры через запятую');
    const colorInput = findSourceInput(sheet, 'Цвета через запятую');
    const sizeBlock = sheet.querySelector('.swe-variant-block [data-swe-sizes]')?.closest('.swe-variant-block');
    const colorBlock = sheet.querySelector('.swe-variant-block [data-swe-colors]')?.closest('.swe-variant-block');

    if (sizeBlock && sizeInput) installFastSelector(sizeBlock, 'size', sizeInput, rebuild);
    if (colorBlock && colorInput) installFastSelector(colorBlock, 'color', colorInput, rebuild);
    ensureStockHeading(sheet);
    document.documentElement.dataset.nevoStage16_2gEditor = BUILD;
  }

  function scheduleEditorDecoration() {
    window.requestAnimationFrame(decorateEditor);
    window.setTimeout(decorateEditor, 80);
    window.setTimeout(decorateEditor, 220);
  }

  function isSellerShareTarget(target) {
    if (!target || !target.closest) return false;
    const nativeRow = target.closest('#sellerWorkspacePage .sn-settings-row');
    if (nativeRow) {
      const title = nativeRow.querySelector('.sn-row-copy strong');
      if (String(title && title.textContent || '').trim() === 'Поделиться магазином') return true;
    }
    const profileButton = target.closest('#sellerWorkspacePage .swprofile-identity .seller-workspace-secondary-action');
    return Boolean(profileButton && String(profileButton.textContent || '').trim() === 'Поделиться');
  }

  function handleCaptureClick(event) {
    const target = event.target;
    if (isSellerShareTarget(target)) {
      event.preventDefault();
      event.stopPropagation();
      event.stopImmediatePropagation();
      shareShopInsideTelegram();
      return;
    }

    if (!target || !target.closest) return;
    if (target.closest('#sellerWorkspacePage .seller-workspace-primary-action') ||
        target.closest('#sellerWorkspacePage .swp-product-open')) {
      scheduleEditorDecoration();
      return;
    }
    if (target.closest('.swe-chip') || target.closest('.swe-chip-add') || target.closest('.swe-preset')) {
      window.setTimeout(decorateEditor, 0);
    }
  }

  function loadStage16_2h() {
    if (document.querySelector('script[data-nevo-stage16-2h-loader]')) return;
    const script = document.createElement('script');
    script.src = './js/stage16-2h-seller-ux.js?v=16.2H.0';
    script.dataset.nevoStage16_2hLoader = '16.2H.0';
    document.head.appendChild(script);
  }

  function loadStage16_2i() {
    if (document.querySelector('script[data-nevo-stage16-2i-loader]')) return;
    const script = document.createElement('script');
    script.src = './js/stage16-2i-seller-ux.js?v=16.2I.0';
    script.dataset.nevoStage16_2iLoader = '16.2I.0';
    document.head.appendChild(script);
  }

  function install() {
    document.documentElement.dataset.nevoStage16_2g = BUILD;
    loadStage16_2h();
    loadStage16_2i();
    /* Window capture runs before legacy document-capture sharing handlers. */
    window.addEventListener('click', handleCaptureClick, true);
    document.addEventListener('focusin', event => {
      if (event.target && event.target.closest && event.target.closest('.swp-editor-sheet')) decorateEditor();
    });
    scheduleEditorDecoration();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', install, { once: true });
  } else {
    install();
  }
})();
