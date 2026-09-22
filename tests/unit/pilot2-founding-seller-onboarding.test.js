'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');

const capabilities = fs.readFileSync('bot/seller_plan_capabilities.py', 'utf8');
const adminService = fs.readFileSync('bot/fastapi_admin_mutation_service.py', 'utf8');
const adminAdapter = fs.readFileSync('bot/fastapi_admin_mutations.py', 'utf8');
const stars = fs.readFileSync('bot/dz_seller_stars_checkout.py', 'utf8');
const superadmin = fs.readFileSync('webapp/superadmin.html', 'utf8');
const admin = fs.readFileSync('webapp/admin.html', 'utf8');
const profile = fs.readFileSync('webapp/js/seller-workspace-profile.js', 'utf8');
const runtime = fs.readFileSync('webapp/js/seller-workspace-runtime.js', 'utf8');
const tariffs = fs.readFileSync('webapp/js/dz-early-launch-tariffs.js', 'utf8');
const terms = fs.readFileSync('webapp/terms.html', 'utf8');
const composition = fs.readFileSync('webapp/js/frontend-core-composition.js', 'utf8');
const workers = fs.readFileSync('bot/fastapi_workers.py', 'utf8');
const index = fs.readFileSync('webapp/index.html', 'utf8');

test('PILOT-2 capability authority defines Free Start Growth honestly', () => {
  assert.match(capabilities, /public_name="Free"/);
  assert.match(capabilities, /product_limit=5/);
  assert.match(capabilities, /public_name="Start"/);
  assert.match(capabilities, /product_limit=30/);
  assert.match(capabilities, /public_name="Growth"/);
  assert.match(capabilities, /product_limit=None/);
  assert.match(capabilities, /ai_description=True/);
  assert.match(capabilities, /SKU и точные остатки/);
  assert.match(capabilities, /Базовая аналитика магазина/);
});

test('effective entitlement is server-owned and expires to Free', () => {
  assert.match(capabilities, /def seller_effective_plan/);
  assert.match(capabilities, /expires_at <= anchor/);
  assert.match(capabilities, /result\["effective_plan"\] = effective_plan/);
  assert.match(profile, /sellerState\.effective_plan \|\| sellerState\.plan/);
  assert.match(runtime, /seller\.effective_plan \|\| seller\.plan/);
  assert.match(stars, /seller_effective_capability\(seller\)/);
});

test('Seller Workspace shows all three tariff capabilities', () => {
  assert.match(tariffs, /name: 'Free'/);
  assert.match(tariffs, /name: 'Start'/);
  assert.match(tariffs, /name: 'Growth'/);
  assert.match(tariffs, /DZ_SELLER_PLAN_CATALOG/);
  assert.match(tariffs, /tariff\.key !== 'free'/);
  assert.match(admin, /Free — до 5 активных товаров/);
  assert.match(admin, /Start — до 30 активных товаров/);
  assert.match(admin, /Growth — без лимита товаров \+ AI-описания/);
});

test('Pilot-10 is an explicit server-authorized Founding Seller grant', () => {
  assert.match(superadmin, /pro:90:pilot10/);
  assert.match(superadmin, /grant_reason: grantReason/);
  assert.match(adminService, /PILOT10_MAX_SELLERS = 10/);
  assert.match(adminService, /PILOT10_PLAN = "pro"/);
  assert.match(adminService, /PILOT10_ACCESS_DAYS = 90/);
  assert.match(adminService, /_validate_pilot10_reservation_sync/);
  assert.match(adminAdapter, /data\.get\("grant_reason"\)/);
});

test('Founding Seller is an entitlement grant, never a fake payment', () => {
  assert.doesNotMatch(adminService, /seller_subscription_orders/);
  assert.match(terms, /Founding Seller \/ Pilot-10/);
  assert.match(terms, /без создания фиктивной оплаты/);
});

test('expired paid access is reconciled to real Free quota', () => {
  assert.match(workers, /_reconcile_expired_seller_entitlements_sync/);
  assert.match(workers, /action="seller\.plan_expired"/);
  assert.match(workers, /"plan": "free", "plan_expires_at": None/);
  assert.match(workers, /FREE_PRODUCT_LIMIT/);
  assert.match(workers, /raise_on_error=True/);
});

test('PILOT-2 entitlement owners remain cached independently from PILOT-3 seller activation UI', () => {
  assert.match(tariffs, /BUILD = 'PILOT2\.0'/);
  assert.match(composition, /DZ_EARLY_LAUNCH_BUILD = 'PILOT2\.0'/);
  assert.match(composition, /seller-workspace-runtime\.js\?v=PILOT2\.0/);
  assert.match(composition, /seller-workspace-profile\.js\?v=PILOT3\.0/);
  assert.match(composition, /DZ_SELLER_TELEGRAM_BUILD = 'PILOT3\.0'/);
  assert.match(index, /frontend-composition\.js\?v=PILOT3\.0/);
});
