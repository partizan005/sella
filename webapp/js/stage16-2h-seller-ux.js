/* Stage 16.2H — Seller Workspace UX corrections after production review.
 * UI/interaction only. No data authority changes, no global observers, no recurring timers.
 */
(function () {
  'use strict';

  const BUILD = '16.2H.0';
  const PICKUP_GROUPS = Object.freeze([
    ['Дагестан', [
      'Махачкала', 'Буйнакск', 'Дагестанские Огни', 'Дербент', 'Избербаш',
      'Каспийск', 'Кизилюрт', 'Кизляр', 'Хасавюрт', 'Южно-Сухокумск'
    ]],
    ['Чеченская Республика', [
      'Грозный', 'Аргун', 'Гудермес', 'Ачхой-Мартан', 'Курчалой', 'Наурская',
      'Ойсхара', 'Серноводское', 'Урус-Мартан', 'Шали', 'Шелковская'
    ]],
    ['Ингушетия', [
      'Магас', 'Назрань', 'Карабулак', 'Малгобек', 'Сунжа'
    ]],
    ['Кабардино-Балкария', [
      'Нальчик', 'Баксан', 'Прохладный', 'Нарткала', 'Майский', 'Терек', 'Тырныауз', 'Чегем'
    ]]
  ]);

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

  function cleanList(value) {
    const seen = new Set();
    return String(value || '')
      .split(',')
      .map(item => item.trim())
      .filter(item => {
        const key = item.toLowerCase();
        if (!item || seen.has(key)) return false;
        seen.add(key);
        return true;
      });
  }

  function haptic() {
    try {
      const feedback = window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback;
      if (feedback && typeof feedback.selectionChanged === 'function') feedback.selectionChanged();
    } catch (_) {}
  }

  function loadCss() {
    if (qs('link[data-nevo-stage16-2h]')) return;
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = './css/stage16-2h-seller-ux.css?v=' + encodeURIComponent(BUILD);
    link.dataset.nevoStage16_2h = BUILD;
    document.head.appendChild(link);
  }

  function sourceInput(sheet, labelStart) {
    const fields = qsa('.swp-field.swe-source-field', sheet);
    for (const field of fields) {
      const label = qs(':scope > span', field);
      if (!label || !String(label.textContent || '').trim().startsWith(labelStart)) continue;
      return qs('input', field);
    }
    return null;
  }

  function rebuildButton(sheet) {
    return qsa('button', sheet).find(button =>
      String(button.textContent || '').includes('Перестроить варианты')
    ) || null;
  }

  function updateSource(input, values, rebuild) {
    if (!input || !rebuild) return;
    input.value = values.join(',');
    input.dispatchEvent(new Event('input', { bubbles: true }));
    rebuild.click();
    haptic();
    scheduleEditorDecoration();
  }

  function customValues(host, input, rebuild) {
    let customHost = qs('.s2h-custom-values', host);
    if (!customHost) {
      customHost = node('div', 's2h-custom-values');
      host.appendChild(customHost);
    }

    const popular = new Set(
      qsa('[data-s2g-choice]', host).map(button => String(button.dataset.s2gChoice || '').toLowerCase())
    );
    const custom = cleanList(input.value).filter(value => !popular.has(value.toLowerCase()));
    customHost.replaceChildren();
    customHost.hidden = custom.length === 0;

    custom.forEach(value => {
      const button = node('button', 's2h-custom-value', value);
      button.type = 'button';
      button.setAttribute('aria-label', 'Убрать ' + value);
      button.addEventListener('click', event => {
        event.preventDefault();
        const next = cleanList(input.value).filter(item => item.toLowerCase() !== value.toLowerCase());
        updateSource(input, next, rebuild);
      });
      customHost.appendChild(button);
    });
  }

  function installCustomEntry(block, kind, input, rebuild) {
    const host = qs('.s2g-fast-select', block);
    if (!host || !input || !rebuild) return;

    let entry = qs('.s2h-custom-entry', host);
    if (!entry) {
      entry = node('div', 's2h-custom-entry');
      const text = node('input');
      text.type = 'text';
      text.autocomplete = 'off';
      text.maxLength = kind === 'size' ? 24 : 50;
      text.placeholder = kind === 'size' ? 'Свой размер' : 'Свой цвет';
      const add = node('button', '', 'Добавить');
      add.type = 'button';

      const commit = () => {
        const value = String(text.value || '').replace(/\s+/g, ' ').trim();
        if (!value) return;
        const values = cleanList(input.value);
        if (!values.some(item => item.toLowerCase() === value.toLowerCase())) values.push(value);
        text.value = '';
        updateSource(input, values, rebuild);
      };

      add.addEventListener('click', event => {
        event.preventDefault();
        commit();
      });
      text.addEventListener('keydown', event => {
        if (event.key !== 'Enter') return;
        event.preventDefault();
        commit();
      });
      entry.append(text, add);
      host.appendChild(entry);
    }

    customValues(host, input, rebuild);
  }

  function markEditorSections(sheet) {
    qsa('.swp-section', sheet).forEach(section => {
      const title = qs('.swp-section-title', section);
      const text = String(title && title.textContent || '').trim();
      let className = '';
      let intro = '';
      if (text === 'Описание') {
        className = 's2h-description-section';
        intro = 'Коротко и понятно опишите товар — этот текст увидит покупатель.';
      } else if (text === 'Размеры, цвета и остатки') {
        className = 's2h-inventory-section';
        intro = 'Сначала выберите варианты, затем укажите точный остаток для каждой комбинации.';
      } else if (text === 'Характеристики') {
        className = 's2h-characteristics-section';
        intro = 'Основные свойства товара — без тесных полей и лишней технической формы.';
      }
      if (!className) return;
      section.classList.add(className);
      if (!qs('.s2h-section-intro', section)) {
        const hint = node('div', 's2h-section-intro', intro);
        if (title && title.nextSibling) section.insertBefore(hint, title.nextSibling);
        else section.appendChild(hint);
      }
    });
  }

  function decorateEditor() {
    const sheet = qs('.swp-editor-sheet');
    if (!sheet || sheet.hidden) return;
    markEditorSections(sheet);
    const rebuild = rebuildButton(sheet);
    if (!rebuild) return;
    const sizes = sourceInput(sheet, 'Размеры через запятую');
    const colors = sourceInput(sheet, 'Цвета через запятую');
    const sizeBlock = qs('.swe-variant-block [data-swe-sizes]', sheet)?.closest('.swe-variant-block');
    const colorBlock = qs('.swe-variant-block [data-swe-colors]', sheet)?.closest('.swe-variant-block');
    if (sizeBlock && sizes) installCustomEntry(sizeBlock, 'size', sizes, rebuild);
    if (colorBlock && colors) installCustomEntry(colorBlock, 'color', colors, rebuild);
    document.documentElement.dataset.nevoStage16_2hEditor = BUILD;
  }

  function scheduleEditorDecoration() {
    [0, 70, 180, 420].forEach(delay => window.setTimeout(decorateEditor, delay));
  }

  function pickupCitySet() {
    return new Set(PICKUP_GROUPS.flatMap(group => group[1]));
  }

  function buildPickupOptions(select) {
    select.replaceChildren();
    const empty = node('option', '', '— Выберите город —');
    empty.value = '';
    select.appendChild(empty);
    PICKUP_GROUPS.forEach(([label, cities]) => {
      const group = document.createElement('optgroup');
      group.label = label;
      cities.forEach(city => {
        const option = node('option', '', city);
        option.value = city;
        group.appendChild(option);
      });
      select.appendChild(group);
    });
    const other = node('option', '', 'Другой город');
    other.value = '__other__';
    select.appendChild(other);
  }

  function decoratePickupCity(profilePanel) {
    const source = qs('[data-swprofile-field="pickup_city"]', profilePanel);
    if (!source) return;
    const field = source.closest('.swprofile-field');
    if (!field) return;

    let control = qs('.s2h-pickup-control', field);
    if (!control) {
      source.classList.add('s2h-pickup-source');
      source.setAttribute('aria-hidden', 'true');
      source.tabIndex = -1;

      control = node('div', 's2h-pickup-control');
      const select = node('select', 'swprofile-input s2h-pickup-select');
      select.setAttribute('aria-label', 'Город самовывоза');
      buildPickupOptions(select);
      const custom = node('input', 'swprofile-input s2h-pickup-custom');
      custom.type = 'text';
      custom.maxLength = 120;
      custom.placeholder = 'Введите город';
      custom.hidden = true;

      const sync = () => {
        if (select.value === '__other__') {
          custom.hidden = false;
          source.value = custom.value.trim();
        } else {
          custom.hidden = true;
          source.value = select.value;
        }
        source.dispatchEvent(new Event('input', { bubbles: true }));
      };
      select.addEventListener('change', () => {
        sync();
        haptic();
      });
      custom.addEventListener('input', sync);
      control.append(select, custom);
      field.appendChild(control);
    }

    const select = qs('.s2h-pickup-select', control);
    const custom = qs('.s2h-pickup-custom', control);
    if (!select || !custom) return;
    const current = String(source.value || '').trim();
    const known = pickupCitySet();
    if (!current) {
      select.value = '';
      custom.hidden = true;
      custom.value = '';
    } else if (known.has(current)) {
      select.value = current;
      custom.hidden = true;
      custom.value = '';
    } else {
      select.value = '__other__';
      custom.hidden = false;
      custom.value = current;
    }
  }

  function moveSubscription(profilePanel) {
    const identity = qs('[data-swprofile-identity]', profilePanel);
    const subscription = qs('[data-swprofile-subscription]', profilePanel);
    if (!identity || !subscription) return;
    subscription.classList.add('s2h-subscription-card');
    if (identity.nextElementSibling !== subscription) identity.after(subscription);
  }

  function decorateProfile() {
    const root = qs('#sellerWorkspacePage');
    if (!root) return;
    const profile = qs('[data-seller-workspace-panel="profile"]', root);
    if (!profile || !profile.classList.contains('is-active')) return;
    moveSubscription(profile);
    decoratePickupCity(profile);
    document.documentElement.dataset.nevoStage16_2hProfile = BUILD;
  }

  function scheduleProfileDecoration() {
    [0, 90, 220, 520, 950].forEach(delay => window.setTimeout(decorateProfile, delay));
  }

  function captureClick(event) {
    const target = event.target;
    if (!target || !target.closest) return;

    if (target.closest('#sellerWorkspacePage .seller-workspace-primary-action') ||
        target.closest('#sellerWorkspacePage .swp-product-open')) {
      scheduleEditorDecoration();
      return;
    }

    if (target.closest('#sellerWorkspacePage [data-seller-workspace-tab="profile"]')) {
      scheduleProfileDecoration();
      return;
    }

    const row = target.closest('#sellerWorkspacePage .sn-settings-row');
    if (row) {
      const title = qs('.sn-row-copy strong', row);
      if (String(title && title.textContent || '').trim() === 'Настройки') scheduleProfileDecoration();
    }

    if (target.closest('.s2g-fast-choice') || target.closest('.swe-stock-step')) {
      scheduleEditorDecoration();
    }
  }

  function install() {
    loadCss();
    document.documentElement.dataset.nevoStage16_2h = BUILD;
    window.addEventListener('click', captureClick, true);
    document.addEventListener('focusin', event => {
      if (event.target && event.target.closest && event.target.closest('.swp-editor-sheet')) {
        decorateEditor();
      }
    });
    scheduleEditorDecoration();
    scheduleProfileDecoration();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', install, { once: true });
  } else {
    install();
  }
})();
