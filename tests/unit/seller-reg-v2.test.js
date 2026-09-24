'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');

const source = fs.readFileSync('bot/bot.py', 'utf8');

function segment(start, end) {
  const from = source.indexOf(start);
  const to = source.indexOf(end, from + start.length);
  assert.ok(from >= 0 && to > from, `missing segment: ${start}`);
  return source.slice(from, to);
}

test('seller menus no longer expose legacy management admin.html entry', () => {
  const sellerMenu = segment('def get_seller_menu(', 'async def send_subscription_menu(');
  const ownerMenu = segment('def get_owner_menu(', 'def get_seller_menu(');
  assert.doesNotMatch(sellerMenu, /text="Управление магазином"/);
  assert.doesNotMatch(ownerMenu, /text="Управление магазином"/);
  assert.doesNotMatch(sellerMenu, /admin\.html/);
  assert.doesNotMatch(ownerMenu, /admin\.html/);
  assert.match(sellerMenu, /build_marketplace_url\(page="seller", seller_view="orders"\)/);
});

test('registration uses canonical launch-readiness validators', () => {
  const registration = segment('# ===== РЕГИСТРАЦИЯ ПРОДАВЦА =====', '# ===== ОДОБРЕНИЕ / ОТКЛОНЕНИЕ =====');
  assert.match(registration, /seller_shop_name_is_meaningful\(shop_name\)/);
  assert.match(registration, /seller_description_is_meaningful\(description\)/);
  assert.match(registration, /"active": False/);
  assert.match(registration, /кабинет продавца с чек-листом запуска/);
  assert.doesNotMatch(registration, /доступ к своей админке/);
});

test('bot moderation has no duplicate seller mutation path', () => {
  const moderation = segment('# ===== ОДОБРЕНИЕ / ОТКЛОНЕНИЕ =====', '# ===== ПОДПИСКА =====');
  assert.doesNotMatch(moderation, /table\("sellers"\)/);
  assert.doesNotMatch(moderation, /seller_action_sync\(/);
  assert.match(moderation, /Superadmin → Продавцы → Заявки/);
  assert.match(moderation, /Открыть Superadmin/);
});


test('standalone Telegram bot imports dependency-free registration policy', () => {
  assert.match(source, /from seller_registration_policy import \(/);
  assert.doesNotMatch(source, /from fastapi_admin_mutation_service import/);
  assert.doesNotMatch(source, /from seller_pilot_onboarding import/);
});


test('legacy tariff activation cannot mutate seller state from polling bot', () => {
  const moderation = segment('# ===== ОДОБРЕНИЕ / ОТКЛОНЕНИЕ =====', '# ===== ПОДПИСКА =====');
  assert.doesNotMatch(moderation, /\.update\(/);
  assert.doesNotMatch(moderation, /table\("sellers"\)/);
  assert.match(moderation, /Ручное изменение тарифа перенесено в Superadmin/);
  assert.match(moderation, /Открыть DZ Seller/);
});
