/* Stage 16.2I — Seller UX micro-polish.
 * UI/interaction only. Uses existing trusted seller APIs, no Supabase browser authority,
 * no MutationObserver and no recurring timers.
 */
(function () {
  'use strict';

  const BUILD = '16.2I.0';
  const STOCK_TTL_MS = 20000;
  const OFFER_MAP = Object.freeze({
    'basic:monthly': 0,
    'basic:yearly': 1,
    'pro:monthly': 2,
    'pro:yearly': 3
  });

  let editorBaseline = '';
  let allowCloseOnce = false;
  let discardOverlay = null;
  let stockCache = null;
  let stockPromise = null;

  function qs(selector, host) {
    return (host || document).querySelector(selector);
  }

  function qsa(selector, host) {
    return Array.from((host || document).querySelectorAll(selector));
  }

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text != null) element.textContent = String(text);
    return element;
  }

  function clean(value, max) {
    return String(value == null ? '' : value)
      .replace(/[\u0000-\u001f\u007f]+/g, ' ')
      .replace(/\s+/g, ' ')
      .trim()
      .slice(0, max || 500);
  }

  function haptic(type) {
    try {
      const feedback = window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback;
      if (!feedback) return;
      if (type && typeof feedback.notificationOccurred === 'function') feedback.notificationOccurred(type);
      else if (typeof feedback.selectionChanged === 'function') feedback.selectionChanged();
    } catch (_) {}
  }

  function loadCss() {
    if (qs('link[data-nevo-stage16-2i]')) return;
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = './css/stage16-2i-seller-ux.css?v=' + encodeURIComponent(BUILD);
    link.dataset.nevoStage16_2i = BUILD;
    document.head.appendChild(link);
  }

  function sellerId() {
    const seller = window._currentSellerProfile || null;
    return seller && seller.id != null ? String(seller.id) : '';
  }

  function initData() {
    return typeof window.getTelegramInitData === 'function'
      ? String(window.getTelegramInitData() || '')
      : '';
  }

  async function post(path, payload) {
    const session = initData();
    if (!session || typeof window.apiJson !== 'function') throw new Error('Откройте DZ через Telegram');
    const result = await window.apiJson(path, {
      method: 'POST',
      timeoutMs: 15000,
      json: {
        init_data: session,
        seller_id: sellerId() || null,
        ...(payload || {})
      }
    });
    if (!result.ok) {
      throw new Error(clean(result.data && result.data.error, 220) || 'Ошибка сервера');
    }
    return result.data || {};
  }

  function editorSheet() {
    const sheet = qs('.swp-editor-sheet');
    const overlay = sheet && sheet.closest('.swp-editor-overlay');
    if (!sheet || !overlay || overlay.hidden || !overlay.classList.contains('is-open')) return null;
    return sheet;
  }

  function editorFingerprint(sheet) {
    if (!sheet) return '';
    const fields = qsa('.swp-input, .swp-select, .swp-textarea, .swp-switch-row input[type="checkbox"]', sheet)
      .map(field => ({
        tag: field.tagName,
        type: field.type || '',
        value: field.type === 'checkbox' ? Boolean(field.checked) : String(field.value || '')
      }));
    const media = qsa('.swp-media-item img', sheet).map(image => String(image.currentSrc || image.src || ''));
    const video = clean(qs('.swp-media-hint', sheet) && qs('.swp-media-hint', sheet).textContent, 160);
    return JSON.stringify({ fields, media, video });
  }

  function captureEditorBaseline() {
    const sheet = editorSheet();
    if (!sheet) return;
    editorBaseline = editorFingerprint(sheet);
    clearInvalid(sheet);
    document.documentElement.dataset.nevoStage16_2iEditorBaseline = BUILD;
  }

  function scheduleBaselineCapture() {
    [0, 40, 120].forEach(delay => window.setTimeout(captureEditorBaseline, delay));
  }

  function isEditorDirty() {
    const sheet = editorSheet();
    return Boolean(sheet && editorBaseline && editorFingerprint(sheet) !== editorBaseline);
  }

  function ensureDiscardOverlay() {
    if (discardOverlay && discardOverlay.isConnected) return discardOverlay;
    const overlay = node('div', 's2i-discard-overlay');
    overlay.hidden = true;
    overlay.setAttribute('role', 'presentation');

    const sheet = node('section', 's2i-discard-sheet');
    sheet.setAttribute('role', 'alertdialog');
    sheet.setAttribute('aria-modal', 'true');
    sheet.setAttribute('aria-labelledby', 's2iDiscardTitle');
    const title = node('h3', '', 'Есть несохранённые изменения');
    title.id = 's2iDiscardTitle';
    sheet.appendChild(title);
    sheet.appendChild(node('p', '', 'Если закрыть редактор сейчас, изменения в товаре будут потеряны.'));

    const actions = node('div', 's2i-discard-actions');
    const keep = node('button', 's2i-discard-continue', 'Продолжить редактирование');
    keep.type = 'button';
    const discard = node('button', 's2i-discard-close', 'Закрыть без сохранения');
    discard.type = 'button';
    keep.addEventListener('click', () => hideDiscardOverlay());
    discard.addEventListener('click', () => {
      hideDiscardOverlay();
      allowCloseOnce = true;
      const close = qs('.swp-editor-close', editorSheet());
      if (close) close.click();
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
    haptic('warning');
  }

  function hideDiscardOverlay() {
    if (!discardOverlay) return;
    discardOverlay.classList.remove('is-open');
    window.setTimeout(() => {
      if (discardOverlay && !discardOverlay.classList.contains('is-open')) discardOverlay.hidden = true;
    }, 180);
  }

  function fieldByLabel(sheet, prefix) {
    return qsa('.swp-field', sheet).find(field => {
      const label = qs(':scope > span', field);
      return String(label && label.textContent || '').trim().startsWith(prefix);
    }) || null;
  }

  function sectionByTitle(sheet, title) {
    return qsa('.swp-section', sheet).find(section => {
      const heading = qs('.swp-section-title', section);
      return String(heading && heading.textContent || '').trim() === title;
    }) || null;
  }

  function clearInvalid(sheet) {
    if (!sheet) return;
    qsa('.s2i-invalid', sheet).forEach(element => element.classList.remove('s2i-invalid'));
  }

  function validationError(sheet) {
    const nameField = fieldByLabel(sheet, 'Название *');
    const nameInput = nameField && qs('input', nameField);
    if (!nameInput || !clean(nameInput.value, 200)) {
      return { target: nameField, focus: nameInput, message: 'Укажите название товара' };
    }

    const priceField = fieldByLabel(sheet, 'Цена, ₽ *');
    const priceInput = priceField && qs('input', priceField);
    const price = Number(priceInput && priceInput.value);
    if (!Number.isFinite(price) || price < 1 || price > 10000000) {
      return { target: priceField, focus: priceInput, message: 'Укажите корректную цену' };
    }

    const categoryField = fieldByLabel(sheet, 'Категория *');
    const category = categoryField && qs('select', categoryField);
    if (!category || !category.value) {
      return { target: categoryField, focus: category, message: 'Выберите категорию' };
    }

    if (category && (category.value === 'clothes' || category.value === 'shoes')) {
      const audienceField = fieldByLabel(sheet, 'Для кого');
      const audience = audienceField && qs('select', audienceField);
      if (!audience || !audience.value) {
        return { target: audienceField, focus: audience, message: 'Укажите, для кого товар' };
      }
    }

    if (!qsa('.swp-media-item', sheet).length) {
      const media = sectionByTitle(sheet, 'Фото и видео');
      return { target: media, focus: qs('.swp-upload-button', media), message: 'Добавьте хотя бы одно фото' };
    }

    const variants = qsa('.swp-variant-row', sheet);
    if (!variants.length || variants.length > 200) {
      const inventory = sectionByTitle(sheet, 'Размеры, цвета и остатки');
      return { target: inventory, focus: qs('button, input', inventory), message: 'Проверьте варианты и остатки' };
    }

    return null;
  }

  function showValidationError(sheet, failure) {
    if (!sheet || !failure) return;
    clearInvalid(sheet);
    if (failure.target) failure.target.classList.add('s2i-invalid');
    const status = qs('.swp-editor-status', sheet);
    if (status) {
      status.textContent = failure.message;
      status.dataset.tone = 'error';
    }
    const target = failure.target || failure.focus;
    if (target && typeof target.scrollIntoView === 'function') {
      target.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
    if (failure.focus && typeof failure.focus.focus === 'function') {
      window.setTimeout(() => failure.focus.focus({ preventScroll: true }), 280);
    }
    haptic('error');
  }

  function installDeleteZone(sheet) {
    const scroll = qs('.swp-editor-scroll', sheet);
    const deleteButton = qs('.swp-delete-button', sheet);
    if (!scroll || !deleteButton) return;
    let zone = qs('.s2i-danger-zone', sheet);
    if (!zone) {
      zone = node('section', 's2i-danger-zone');
      const copy = node('div', 's2i-danger-copy');
      copy.appendChild(node('strong', '', 'Удаление товара'));
      copy.appendChild(node('span', '', 'Товар исчезнет из магазина. Это действие нельзя отменить.'));
      zone.appendChild(copy);
      scroll.appendChild(zone);
    }
    if (deleteButton.parentElement !== zone) zone.appendChild(deleteButton);
    deleteButton.textContent = 'Удалить товар';
    zone.hidden = deleteButton.hidden;
  }

  function decorateEditor() {
    const sheet = editorSheet();
    if (!sheet) return;
    installDeleteZone(sheet);
    document.documentElement.dataset.nevoStage16_2iEditor = BUILD;
  }

  function scheduleEditorDecoration() {
    [0, 70, 180, 420].forEach(delay => window.setTimeout(decorateEditor, delay));
  }

  async function fetchAllProducts() {
    const rows = [];
    let offset = 0;
    const limit = 200;
    while (offset <= 2000) {
      const data = await post('/seller-products', { limit, offset });
      const page = Array.isArray(data.products) ? data.products : [];
      rows.push(...page);
      if (!(data.pagination && data.pagination.has_more === true)) break;
      offset += limit;
    }
    return rows;
  }

  async function fetchVariants() {
    const data = await post('/seller-product-variants');
    return Array.isArray(data.variants) ? data.variants : [];
  }

  function totalFromProduct(product, variantTotals) {
    const id = product && product.id != null ? String(product.id) : '';
    if (id && variantTotals.has(id)) return variantTotals.get(id);
    if (product && product.size_stock && typeof product.size_stock === 'object') {
      return Object.values(product.size_stock).reduce((sum, value) => sum + Math.max(0, Number(value) || 0), 0);
    }
    return Math.max(0, Number(product && product.stock) || 0);
  }

  async function loadStockSnapshot(force) {
    const fresh = stockCache && (Date.now() - stockCache.at < STOCK_TTL_MS);
    if (!force && fresh) {
      decorateProductStocks();
      return stockCache;
    }
    if (stockPromise) return stockPromise;
    stockPromise = Promise.all([fetchAllProducts(), fetchVariants()])
      .then(([products, variants]) => {
        const totals = new Map();
        variants.forEach(row => {
          const id = row && row.product_id != null ? String(row.product_id) : '';
          if (!id) return;
          totals.set(id, (totals.get(id) || 0) + Math.max(0, Number(row.stock) || 0));
        });
        stockCache = { at: Date.now(), products, totals };
        decorateProductStocks();
        return stockCache;
      })
      .catch(() => null)
      .finally(() => { stockPromise = null; });
    return stockPromise;
  }

  function productMatches(product, query) {
    if (!query) return true;
    return [product && product.name, product && product.brand, product && product.category, product && product.subcategory]
      .some(value => clean(value, 180).toLowerCase().includes(query));
  }

  function decorateProductStocks() {
    if (!stockCache) return;
    const panel = qs('#sellerWorkspacePage [data-seller-workspace-panel="products"].is-active');
    if (!panel) return;
    const search = qs('.swp-search', panel);
    const query = clean(search && search.value, 180).toLowerCase();
    const filtered = stockCache.products.filter(product => productMatches(product, query));
    const cards = qsa('.swp-product-card', panel);
    cards.forEach((card, index) => {
      const product = filtered[index];
      const copy = qs('.seller-product-copy', card);
      if (!product || !copy) return;
      const total = totalFromProduct(product, stockCache.totals);
      let label = qs('.s2i-stock-line', copy);
      if (!label) {
        label = node('small', 's2i-stock-line');
        copy.appendChild(label);
      }
      label.classList.remove('is-low', 'is-empty');
      if (total <= 0) {
        label.textContent = 'Нет в наличии';
        label.classList.add('is-empty');
      } else if (total <= 3) {
        label.textContent = `Осталось ${total}`;
        label.classList.add('is-low');
      } else {
        label.textContent = `Остаток ${total}`;
      }
    });
    document.documentElement.dataset.nevoStage16_2iStock = BUILD;
  }

  function scheduleStock(force) {
    [120, 420, 900].forEach((delay, index) => {
      window.setTimeout(() => loadStockSnapshot(Boolean(force && index === 0)), delay);
    });
  }

  function currentPlanCode(subscription) {
    const text = clean(qs('.swprofile-plan-summary strong', subscription) && qs('.swprofile-plan-summary strong', subscription).textContent, 40).toLowerCase();
    if (text === 'бизнес') return 'basic';
    if (text === 'pro') return 'pro';
    return '';
  }

  function priceFromSource(button) {
    const span = button && qs('span', button);
    if (span) return clean(span.textContent, 80);
    return clean(button && button.dataset.s2iPrice, 80) || '—';
  }

  function decorateSubscription() {
    const subscription = qs('#sellerWorkspacePage [data-swprofile-subscription]');
    if (!subscription) return;
    const source = qs('.swprofile-offers', subscription);
    const buttons = source ? qsa('.swprofile-offer', source) : [];
    if (!source || buttons.length < 4) return;

    buttons.forEach(button => {
      if (!button.dataset.s2iPrice) button.dataset.s2iPrice = priceFromSource(button);
    });
    source.classList.add('s2i-payment-source');
    const sourceTitle = qsa(':scope > h4', subscription).find(title => clean(title.textContent, 80) === 'Выбрать тариф');
    if (sourceTitle) sourceTitle.classList.add('s2i-payment-source-title');
    const sourceTerms = qs('.swprofile-terms', subscription);
    if (sourceTerms) sourceTerms.classList.add('s2i-payment-source-terms');

    let manager = qs('.s2i-plan-manager', subscription);
    if (!manager) {
      manager = node('section', 's2i-plan-manager');
      manager.dataset.period = 'monthly';
      manager.dataset.plan = '';

      const head = node('div', 's2i-plan-manager-head');
      head.appendChild(node('h4', '', 'Сменить тариф'));
      head.appendChild(node('p', '', 'Сначала выберите период и тариф. Оплата откроется только после подтверждения.'));
      manager.appendChild(head);

      const period = node('div', 's2i-period-switch');
      [['monthly', 'Месяц'], ['yearly', 'Год']].forEach(([value, label]) => {
        const button = node('button', 's2i-period-button' + (value === 'monthly' ? ' is-selected' : ''), label);
        button.type = 'button';
        button.dataset.period = value;
        button.setAttribute('aria-pressed', value === 'monthly' ? 'true' : 'false');
        button.addEventListener('click', () => {
          manager.dataset.period = value;
          qsa('.s2i-period-button', manager).forEach(item => {
            const selected = item.dataset.period === value;
            item.classList.toggle('is-selected', selected);
            item.setAttribute('aria-pressed', String(selected));
          });
          renderPlanOptions(manager, subscription, buttons);
          haptic();
        });
        period.appendChild(button);
      });
      manager.appendChild(period);
      manager.appendChild(node('div', 's2i-plan-options'));

      const continueButton = node('button', 's2i-plan-continue', 'Продолжить');
      continueButton.type = 'button';
      continueButton.disabled = true;
      continueButton.addEventListener('click', () => {
        const key = `${manager.dataset.plan}:${manager.dataset.period}`;
        const index = OFFER_MAP[key];
        const sourceButton = Number.isInteger(index) ? buttons[index] : null;
        if (!sourceButton || sourceButton.disabled) return;
        manager.dataset.pending = '1';
        continueButton.disabled = true;
        continueButton.textContent = 'Открываем оплату…';
        sourceButton.click();
        [400, 1400, 3500, 8000].forEach(delay => window.setTimeout(() => syncSubscriptionPending(manager, buttons), delay));
      });
      manager.appendChild(continueButton);
      manager.appendChild(node('small', 's2i-plan-note', 'Сейчас оплата проходит через Telegram Stars. Способ оплаты можно будет заменить без изменения этого сценария выбора тарифа.'));

      if (sourceTitle) sourceTitle.before(manager);
      else source.before(manager);
    }

    renderPlanOptions(manager, subscription, buttons);
    syncSubscriptionPending(manager, buttons);
    document.documentElement.dataset.nevoStage16_2iSubscription = BUILD;
  }

  function renderPlanOptions(manager, subscription, buttons) {
    const host = qs('.s2i-plan-options', manager);
    const continueButton = qs('.s2i-plan-continue', manager);
    if (!host || !continueButton) return;
    const period = manager.dataset.period === 'yearly' ? 'yearly' : 'monthly';
    const selectedPlan = manager.dataset.plan || '';
    const current = currentPlanCode(subscription);
    host.replaceChildren();

    [['basic', 'Бизнес'], ['pro', 'Pro']].forEach(([plan, label]) => {
      const index = OFFER_MAP[`${plan}:${period}`];
      const sourceButton = buttons[index];
      const option = node('button', 's2i-plan-option' + (selectedPlan === plan ? ' is-selected' : ''));
      option.type = 'button';
      option.dataset.plan = plan;
      option.setAttribute('aria-pressed', selectedPlan === plan ? 'true' : 'false');
      const top = node('span', 's2i-plan-option-top');
      top.appendChild(node('strong', '', label));
      if (current === plan) top.appendChild(node('span', 's2i-current-badge', 'Текущий'));
      option.appendChild(top);
      option.appendChild(node('span', 's2i-plan-price', priceFromSource(sourceButton)));
      option.addEventListener('click', () => {
        manager.dataset.plan = plan;
        renderPlanOptions(manager, subscription, buttons);
        haptic();
      });
      host.appendChild(option);
    });

    const pending = manager.dataset.pending === '1';
    continueButton.disabled = pending || !manager.dataset.plan;
    if (!pending) continueButton.textContent = 'Продолжить';
  }

  function syncSubscriptionPending(manager, buttons) {
    if (!manager || !manager.isConnected) return;
    if (manager.dataset.pending !== '1') return;
    if (buttons.some(button => button.disabled)) return;
    manager.dataset.pending = '';
    const continueButton = qs('.s2i-plan-continue', manager);
    if (continueButton) {
      continueButton.textContent = 'Продолжить';
      continueButton.disabled = !manager.dataset.plan;
    }
  }

  function scheduleProfileDecoration() {
    [0, 100, 260, 650, 1200].forEach(delay => window.setTimeout(decorateSubscription, delay));
  }

  function isProductOpenTarget(target) {
    return Boolean(target && target.closest && (
      target.closest('#sellerWorkspacePage .seller-workspace-primary-action') ||
      target.closest('#sellerWorkspacePage .swp-product-open')
    ));
  }

  function isProductsNavigation(target) {
    if (!target || !target.closest) return false;
    if (target.closest('#sellerWorkspacePage [data-seller-workspace-tab="products"]')) return true;
    const row = target.closest('#sellerWorkspacePage .sn-settings-row');
    const title = row && qs('.sn-row-copy strong', row);
    return clean(title && title.textContent, 50) === 'Товары';
  }

  function isProfileNavigation(target) {
    if (!target || !target.closest) return false;
    if (target.closest('#sellerWorkspacePage [data-seller-workspace-tab="profile"]')) return true;
    const row = target.closest('#sellerWorkspacePage .sn-settings-row');
    const title = row && qs('.sn-row-copy strong', row);
    return clean(title && title.textContent, 50) === 'Настройки';
  }

  function handleCaptureClick(event) {
    const target = event.target;
    if (!target || !target.closest) return;

    const closeButton = target.closest('.swp-editor-close');
    const overlay = target.classList && target.classList.contains('swp-editor-overlay') ? target : null;
    if (closeButton || overlay) {
      if (allowCloseOnce) {
        allowCloseOnce = false;
        editorBaseline = '';
        return;
      }
      if (isEditorDirty()) {
        event.preventDefault();
        event.stopPropagation();
        event.stopImmediatePropagation();
        showDiscardOverlay();
        return;
      }
      editorBaseline = '';
    }

    const save = target.closest('.swp-save-button');
    if (save) {
      const sheet = editorSheet();
      const failure = validationError(sheet);
      if (failure) {
        event.preventDefault();
        event.stopPropagation();
        event.stopImmediatePropagation();
        showValidationError(sheet, failure);
        return;
      }
      clearInvalid(sheet);
      [1400, 3800, 9000].forEach(delay => window.setTimeout(() => loadStockSnapshot(true), delay));
      return;
    }

    if (isProductOpenTarget(target)) {
      scheduleEditorDecoration();
      scheduleBaselineCapture();
      return;
    }

    if (isProductsNavigation(target)) {
      scheduleStock(true);
      return;
    }

    if (isProfileNavigation(target)) {
      scheduleProfileDecoration();
    }
  }

  function install() {
    loadCss();
    document.documentElement.dataset.nevoStage16_2i = BUILD;
    window.addEventListener('click', handleCaptureClick, true);

    document.addEventListener('input', event => {
      const target = event.target;
      if (target && target.matches && target.matches('#sellerWorkspacePage .swp-search')) {
        window.requestAnimationFrame(decorateProductStocks);
      }
      if (target && target.closest && target.closest('.swp-editor-sheet')) {
        const sheet = editorSheet();
        if (sheet) clearInvalid(sheet);
      }
    });

    document.addEventListener('change', event => {
      const target = event.target;
      if (target && target.closest && target.closest('.swp-editor-sheet')) {
        const sheet = editorSheet();
        if (sheet) clearInvalid(sheet);
      }
    });

    document.addEventListener('focusin', event => {
      if (event.target && event.target.closest && event.target.closest('.swp-editor-sheet')) decorateEditor();
    });

    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState !== 'visible') return;
      scheduleProfileDecoration();
      scheduleStock(false);
    });
    window.addEventListener('focus', () => {
      scheduleProfileDecoration();
      scheduleStock(false);
    });

    scheduleEditorDecoration();
    scheduleProfileDecoration();
    scheduleStock(false);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', install, { once: true });
  } else {
    install();
  }
})();
