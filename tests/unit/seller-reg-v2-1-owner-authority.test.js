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

test('bare start resolves owner authority before seller state', () => {
  const start = segment('@dp.message(Command("start"))', '@dp.callback_query(F.data == "menu_become_seller")');
  const ownerGate = start.indexOf('if message.from_user.id == ADMIN_CHAT_ID:');
  const sellerLookup = start.indexOf('seller, seller_rows = get_canonical_seller(message.from_user.id)');
  assert.ok(ownerGate >= 0, 'owner gate must exist');
  assert.ok(sellerLookup > ownerGate, 'owner gate must precede seller lookup');
  assert.match(start, /reply_markup=get_owner_menu\(\)/);
  assert.match(start, /DZ · режим владельца/);
});

test('owner gate does not bypass supported start deep-links', () => {
  const start = segment('@dp.message(Command("start"))', '@dp.callback_query(F.data == "menu_become_seller")');
  const ownerGate = start.indexOf('if message.from_user.id == ADMIN_CHAT_ID:');
  for (const marker of [
    "if message.text and 'terms' in message.text:",
    "if message.text and 'subscription' in message.text:",
    "if message.text and 'seller_contact_' in message.text:",
    "if message.text and 'contact_' in message.text:",
    "if message.text and 'shop_' in message.text:",
    "if message.text and 'product_' in message.text:",
  ]) {
    assert.ok(start.indexOf(marker) >= 0 && start.indexOf(marker) < ownerGate, marker);
  }
});

test('owner menu remains independent of seller admin.html state', () => {
  const ownerMenu = segment('def get_owner_menu(', 'def get_seller_menu(');
  assert.match(ownerMenu, /text="Суперадмин"/);
  assert.match(ownerMenu, /callback_data="emoji_setup_start"/);
  assert.doesNotMatch(ownerMenu, /admin\.html/);
  assert.doesNotMatch(ownerMenu, /seller_id=/);
});
