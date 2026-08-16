'use strict';

const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const read = relative => fs.readFileSync(path.join(ROOT, relative), 'utf8');
const requireTrue = (condition, message) => {
    if (!condition) throw new Error(`STAGE16_5_REGRESSION: ${message}`);
};

const composition = read('webapp/js/frontend-composition.js');
const seller = read('webapp/js/stage16-5-seller-size-fit.js');
const dirtyGuard = read('webapp/js/stage16-5-editor-dirty-guard.js');
const buyer = read('webapp/js/stage16-5-buyer-size-fit.js');
const css = read('webapp/css/stage16-5-size-fit.css');
const marketplace = read('webapp/js/marketplace-app.js');
const sellerProducts = read('webapp/js/seller-workspace-products.js');

requireTrue(composition.includes("const DZ_STAGE16_5_BUILD = '16.5.5'"), 'shared runtime must pin the Stage 16.5.5 cache-busted loader build');
requireTrue(composition.includes('stage16-5-seller-size-fit.js'), 'seller Stage 16.5 module must load globally');
requireTrue(composition.includes('stage16-5-editor-dirty-guard.js'), 'seller unsaved-edit guard must load with Stage 16.5');
requireTrue(composition.includes('stage16-5-buyer-size-fit.js'), 'buyer Stage 16.5 module must load globally');
requireTrue(composition.includes('stage16-5-size-fit.css'), 'Stage 16.5 canonical CSS must load globally');
requireTrue(composition.includes('isAdmin || isSuperadmin'), 'Stage 16.5 composition must stay out of legacy admin and superadmin pages');

requireTrue(seller.includes("new Set(['small', 'true_to_size', 'large'])"), 'size behavior must use a dedicated enum');
requireTrue(seller.includes("['small','Маломерит']"), 'seller must expose small sizing');
requireTrue(seller.includes("['true_to_size','Размер в размер']"), 'seller must expose true-to-size sizing');
requireTrue(seller.includes("['large','Большемерит']"), 'seller must expose large sizing');
requireTrue(seller.includes('extras.size_behavior'), 'seller mutation boundary must persist size_behavior in extra_fields');
requireTrue(seller.includes('extras.size_chart'), 'seller mutation boundary must persist size_chart in extra_fields');
requireTrue(seller.includes('extras.size_scheme'), 'seller mutation boundary must persist size_scheme in extra_fields');
requireTrue(seller.includes('automaticSizeChart'), 'seller must build the automatic DZ size guide');
requireTrue(seller.includes("source: 'dz_standard'"), 'automatic size guides must identify DZ as their source');
requireTrue(seller.includes('chart.rows.length ? chart : null'), 'empty automatic charts must not be advertised to buyers');
requireTrue(seller.includes("category === 'shoes'"), 'seller chart must distinguish shoes from clothing');
requireTrue(seller.includes('foot_cm'), 'shoe chart must support per-size foot length');
requireTrue(seller.includes('chest') && seller.includes('waist') && seller.includes('hips'), 'clothing chart must support standard measurements');
requireTrue(sellerProducts.includes("['fit', 'Посадка'"), 'existing garment fit/cut field must remain separate');
requireTrue(sellerProducts.includes("['Slim','Regular','Oversize','Loose']"), 'garment cut values must remain unchanged');

requireTrue(seller.includes("normalized === '/seller-product-variants'"), 'seller migration UX must inspect trusted variant response');
requireTrue(seller.includes('is_unassigned: row.is_unassigned === true'), 'seller migration UX must retain legacy-unassigned metadata');
requireTrue(seller.includes('stock_pool_id:'), 'seller migration UX must retain stock-pool metadata');
requireTrue(seller.includes('Старые остатки по размерам'), 'seller must identify legacy stock in plain language');
requireTrue(seller.includes('не номера SKU'), 'seller must explain what the legacy numbers mean');
requireTrue(seller.includes('Распределить по цветам'), 'legacy migration must require an explicit seller action');
requireTrue(seller.includes('dzLegacyPrepared'), 'legacy migration must track explicit preparation state');
requireTrue(seller.includes("startsWith('Перестроить варианты')"), 'migration must still reuse the canonical exact-SKU matrix builder');
requireTrue(seller.includes("start.addEventListener('click'"), 'exact-SKU rebuild must be bound to an explicit seller click');
requireTrue(seller.includes('activeMigration.prepared = true') && seller.includes('rebuild?.click();'), 'legacy rebuild must happen only after the migration is explicitly prepared');
requireTrue(seller.includes('Распределите остаток отдельно по каждому размеру'), 'legacy migration must fail closed on per-size quantity mismatch');
requireTrue(seller.includes("window.showToast?.('Сначала распределите старые остатки по цветам.')"), 'save must fail closed before explicit legacy distribution');
requireTrue(!seller.includes('window.confirm(`Проверьте распределение старого остатка:'), 'unsafe confirmation path must be removed');
requireTrue(!seller.includes('/send-order'), 'seller size-fit runtime must not own order business logic');
requireTrue(!/supabase/i.test(seller), 'seller size-fit runtime must remain backend-only and not create a Supabase browser path');

requireTrue(dirtyGuard.includes('stageFingerprint'), 'seller dirty guard must track Stage 16.5-only fields');
requireTrue(dirtyGuard.includes('coreFingerprint'), 'seller dirty guard must defer to the canonical editor when core fields are dirty');
requireTrue(dirtyGuard.includes('Есть несохранённые изменения размера и посадки'), 'size-fit-only edits must warn before accidental close');
requireTrue(dirtyGuard.includes('event.stopImmediatePropagation()'), 'cancelled close must stop the canonical close handler');

requireTrue(buyer.includes('variant.stock_pool_id'), 'buyer cart must identify shared physical stock pools');
requireTrue(buyer.includes('product:${productKey}:pool:'), 'shared pool must have one physical inventory scope');
requireTrue(buyer.includes('product:${productKey}:variant:'), 'ready SKU must keep an independent exact-variant scope');
requireTrue(buyer.includes('validatePools'), 'cart checkout must validate shared-pool totals');
requireTrue(buyer.includes('window.validateCartAvailability = function'), 'shared-pool validation must guard the existing checkout validation');
requireTrue(buyer.includes('window.changeQty = function'), 'quantity changes must use physical inventory scope');
requireTrue(buyer.includes('(candidate.color || null) !== availability.color'), 'ready variants must not incorrectly share stock across colors');
requireTrue(buyer.includes('quantity(physical.key, -1)'), 'add-to-cart must count sibling colors backed by the same pool');
requireTrue(buyer.includes("order.textContent = 'Проверьте общий остаток'"), 'cart must visibly fail closed on shared-pool over-allocation');
requireTrue(!buyer.includes('/send-order'), 'buyer compatibility runtime must not replace server order authority');

requireTrue(buyer.includes('const source = extras(product).size_chart'), 'buyer size guide must come from the product record');
requireTrue(buyer.includes("link.style.display = 'none'"), 'buyer must hide size guide when a product has no persisted size chart');
requireTrue(buyer.includes("config ? config.title : 'Таблица размеров'"), 'product size CTA must compactly expose fit or size table');
requireTrue(buyer.includes("['Маломерит'"), 'buyer must explain small sizing');
requireTrue(buyer.includes("['Размер в размер'"), 'buyer must explain true-to-size sizing');
requireTrue(buyer.includes("['Большемерит'"), 'buyer must explain large sizing');
requireTrue(!buyer.includes("{ size: 'XS'"), 'buyer runtime itself must not carry a universal clothing table');
requireTrue(!buyer.includes("{ size: '36', val:"), 'buyer runtime itself must not carry a universal shoe table');

requireTrue(marketplace.includes('const sourceKey = variant.stock_pool_id'), 'existing catalog stock display must keep physical-pool deduplication');
requireTrue(marketplace.includes('getExactProductVariant(product, size, color)'), 'existing buyer availability must stay exact-variant based');

requireTrue(css.includes('.dz-product-size-behavior'), 'buyer fit compatibility styling must remain available');
requireTrue(css.includes('.dz-size-behavior-option.is-selected'), 'seller behavior selection must have canonical state styling');
requireTrue(css.includes('.dz-size-chart-editor-table'), 'base Stage 16.5 size table styling must remain available for compatibility');
requireTrue(css.includes('.dz-legacy-inventory'), 'legacy inventory migration must have a visible warning surface');
requireTrue(css.includes('[data-shared-stock-pool="1"]'), 'shared-pool cart state must have an explicit UI marker');

for (const source of [seller, buyer, dirtyGuard]) {
    requireTrue(!source.includes('new MutationObserver'), 'Stage 16.5 must not add MutationObserver polling');
    requireTrue(!source.includes('setInterval('), 'Stage 16.5 must not add recurring timers');
    requireTrue(!source.includes('service_role'), 'Stage 16.5 frontend must not contain privileged credentials');
}

console.log('STAGE16_5_INVENTORY_SIZE_FIT_REGRESSION_OK');
