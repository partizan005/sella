'use strict';

const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const index = fs.readFileSync(path.join(root, 'webapp', 'index.html'), 'utf8');
const app = fs.readFileSync(path.join(root, 'webapp', 'js', 'marketplace-app.js'), 'utf8');
const css = fs.readFileSync(path.join(root, 'webapp', 'css', 'profile-v2.css'), 'utf8');

const requiredIndex = [
  'data-build="3C.34.0-release-security-gate"',
  '<div class="profile-v2-section-label">NEVO</div>',
  '<strong>Управление платформой</strong>',
  '<small>Продавцы, заказы и безопасность</small>',
  '<div class="profile-v2-section-label">Настройки</div>',
  '<strong>Оформление</strong>',
  'id="themeAppearanceValue"',
  'Добавить на экран «Домой»',
  '<strong>Помощь с заказом</strong>',
  '<small>Возврат, обмен и доставка</small>',
  '<small>Мы всегда на связи</small>',
  'id="themeAppearanceOverlay"',
  'data-theme-mode="system"',
  'data-theme-mode="light"',
  'data-theme-mode="dark"',
  '<strong>Авто</strong>',
  'id="themeAppearanceValue">Авто</span>'
];

for (const token of requiredIndex) {
  if (!index.includes(token)) {
    throw new Error(`Missing native profile token in index.html: ${token}`);
  }
}

const forbiddenProfileCopy = [
  '<strong>Супер Админ</strong>',
  '<div class="profile-v2-section-label">Приложение</div>',
  '<strong id="themeToggleText">Светлая тема</strong>',
  '<strong>На экран телефона</strong>',
  '<span class="profile-v2-row-copy"><strong>Возврат и обмен</strong></span>'
];

for (const token of forbiddenProfileCopy) {
  if (index.includes(token)) {
    throw new Error(`Legacy profile copy remains: ${token}`);
  }
}

const requiredApp = [
  'function getThemeAppearanceMode()',
  'function resolveThemeAppearance(mode)',
  'window.Telegram.WebApp.colorScheme',
  "window.Telegram.WebApp.onEvent('themeChanged'",
  'function openThemeAppearanceSheet()',
  'function closeThemeAppearanceSheet()',
  'function setThemeAppearance(mode)',
  "localStorage.setItem('nevo_theme_mode', mode)",
  "getThemeAppearanceMode() === 'system'",
  "const labels = { system: 'Авто'"
];

for (const token of requiredApp) {
  if (!app.includes(token)) {
    throw new Error(`Missing appearance behavior in marketplace-app.js: ${token}`);
  }
}

const requiredCss = [
  '.profile-v2-row-trailing',
  '.theme-appearance-overlay',
  '.theme-appearance-sheet',
  '.theme-appearance-option.is-active',
  'body.theme-dark-premium .theme-appearance-sheet'
];

for (const token of requiredCss) {
  if (!css.includes(token)) {
    throw new Error(`Missing appearance styling in profile-v2.css: ${token}`);
  }
}

console.log('Native profile settings regression: PASSED');
