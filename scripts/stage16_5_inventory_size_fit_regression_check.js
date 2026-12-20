'use strict';

const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const read = relative => fs.readFileSync(path.join(ROOT, relative), 'utf8');
const requireTrue = (condition, message) => {
    if (!condition) throw new Error(`STAGE16_5_REGRESSION: ${message}`);
};

const composition = read('webapp/js/frontend-composition.js') + '\n' + read('webapp/js/frontend-core-composition.js');
const seller = read('webapp/js/stage16-5-seller-size-fit.js');
const dirtyGuard = read('webapp/js/stage16-5-editor-dirty-guard.js');
const buyerSizeFit = read('webapp/js/dz-buyer-size-fit.js');
const buyerStockPools = read('webapp/js/dz-buyer-stock-pools.js');
const sellerCss = read('webapp/css/dz-seller-size-fit.css');
const buyerCss = read('webapp/css/dz-buyer-size-fit.css');
const stockCss = read('webapp/css/dz-buyer-stock-pools.css');
const productCss = read('webapp/css/dz-buyer-product.css');
const marketplace = read('webapp/js/marketplace-app.js');
const sellerProducts = read('webapp/js/seller-workspace-products.js');

requireTrue(composition.includes("const DZ_STAGE16_5_BUILD = 'SUPERADMIN2B.0'"), 'seller Stage 16.5 compatibility build must stay pinned');
requireTrue(composition.includes("const DZ_BUYER_SIZE_FIT_BUILD = 'SUPERADMIN2B.0'"), 'canonical buyer size-fit build must stay pinned');
requireTrue(composition.includes("const DZ_BUYER_STOCK_POOLS_BUILD = '1.0.0'"), 'canonical buyer stock-pool build must stay pinned');
requireTrue(composition.includes("const DZ_BUYER_PRODUCT_BUILD = 'PILOT3.1.6B.9'"), 'canonical buyer PDP build must stay pinned');
requireTrue(composition.includes('stage16-5-seller-size-fit.js'), 'seller Stage 16.5 module must remain composed');
requireTrue(composition.includes('stage16-5-editor-dirty-guard.js'), 'seller unsaved-edit guard must remain composed');
for (const asset of ['dz-seller-size-fit.css', 'dz-buyer-size-fit.css', 'dz-buyer-stock-pools.css', 'dz-buyer-product.css', 'dz-buyer-size-fit.js', 'dz-buyer-stock-pools.js', 'dz-buyer-product.js']) {
    requireTrue(composition.includes(asset), `canonical ownership asset must remain composed: ${asset}`);
}
requireTrue(!composition.includes('stage16-5-buyer-size-fit.js'), 'retired mixed buyer runtime must not return');
requireTrue(!composition.includes('stage16-5-size-fit.css'), 'retired mixed Stage 16.5 stylesheet must not return');
requireTrue(composition.includes('isAdmin || isSuperadmin'), 'seller compatibility composition must stay out of legacy admin and superadmin pages');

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
requireTrue(seller.includes("productTypeForCategory(category)") && seller.includes("productType === 'shoes'"), 'seller chart must distinguish shoes from clothing');
requireTrue(seller.includes('foot_cm'), 'shoe chart must support per-size foot length');
requireTrue(seller.includes('chest') && seller.includes('waist') && seller.includes('hips'), 'clothing chart must support standard measurements');
requireTrue(sellerProducts.includes("['fit', 'Посадка'"), 'existing garment fit/cut field must remain separate');
requireTrue(sellerProducts.includes("['Slim','Regular','Oversize','Loose']"), 'garment cut values must remain unchanged');

requireTrue(seller.includes("normalized === '/seller-product-variants'"), 'seller migration UX must inspect trusted variant response');
requireTrue(seller.includes('is_unassigned: row.is_unassigned === true'), 'seller migration UX must retain legacy-unassigned metadata');
requireTrue(seller.includes('stock_pool_id:'), 'seller migration UX must retain stock-pool metadata');
requireTrue(seller.includes('Старые остатки по размерам'), 'seller must identify legacy stock in plain language');
requireTrue(seller.includes('Распределить по цветам'), 'legacy migration must require an explicit seller action');
requireTrue(seller.includes('dzLegacyPrepared'), 'legacy migration must track explicit preparation state');
requireTrue(seller.includes("startsWith('Перестроить варианты')"), 'migration must still reuse the canonical exact-SKU matrix builder');
requireTrue(seller.includes("start.addEventListener('click'"), 'exact-SKU rebuild must be bound to an explicit seller click');
requireTrue(seller.includes('activeMigration.prepared = true') && seller.includes('rebuild?.click();'), 'legacy rebuild must happen only after the migration is explicitly prepared');
requireTrue(seller.includes('Распределите остаток отдельно по каждому размеру'), 'legacy migration must fail closed on per-size quantity mismatch');
requireTrue(seller.includes("window.showToast?.('Сначала распределите старые остатки по цветам.')"), 'save must fail closed before explicit legacy distribution');
requireTrue(!seller.includes('/send-order'), 'seller size-fit runtime must not own order business logic');
requireTrue(!/supabase/i.test(seller), 'seller size-fit runtime must remain backend-only and not create a Supabase browser path');

requireTrue(dirtyGuard.includes('stageFingerprint'), 'seller dirty guard must track Stage 16.5-only fields');
requireTrue(dirtyGuard.includes('coreFingerprint'), 'seller dirty guard must defer to the canonical editor when core fields are dirty');
requireTrue(dirtyGuard.includes('Есть несохранённые изменения размера и посадки'), 'size-fit-only edits must warn before accidental close');
requireTrue(dirtyGuard.includes('event.stopImmediatePropagation()'), 'cancelled close must stop the canonical close handler');
requireTrue((dirtyGuard.match(/new MutationObserver/g) || []).length === 1, 'dirty guard may use exactly one bounded initialization observer');
requireTrue(dirtyGuard.includes('new MutationObserver(captureStageBaselineWhenReady)'), 'dirty guard observer must only capture the initialized size-fit baseline');
requireTrue(dirtyGuard.includes('stageBaselineObserver.disconnect()'), 'dirty guard initialization observer must disconnect explicitly');
requireTrue(dirtyGuard.includes('stageBaselineObserver = null'), 'dirty guard initialization observer must release its reference after disconnect');
requireTrue(dirtyGuard.includes("attributeFilter: ['aria-hidden']"), 'dirty guard observer must release itself when the editor closes before size-fit initialization');

requireTrue(buyerStockPools.includes('variant.stock_pool_id'), 'buyer cart must identify shared physical stock pools');
requireTrue(buyerStockPools.includes('product:${productKey}:pool:'), 'shared pool must have one physical inventory scope');
requireTrue(buyerStockPools.includes('product:${productKey}:variant:'), 'ready SKU must keep an independent exact-variant scope');
requireTrue(buyerStockPools.includes('validatePools'), 'cart checkout must validate shared-pool totals');
requireTrue(buyerStockPools.includes('window.validateCartAvailability = function'), 'shared-pool validation must guard the existing checkout validation');
requireTrue(buyerStockPools.includes('window.changeQty = function'), 'quantity changes must use physical inventory scope');
requireTrue(buyerStockPools.includes('quantity(physical.key, -1)'), 'add-to-cart must count sibling colors backed by the same pool');
requireTrue(buyerStockPools.includes("order.textContent = 'Проверьте общий остаток'"), 'cart must visibly fail closed on shared-pool over-allocation');
requireTrue(!buyerStockPools.includes('/send-order'), 'buyer stock compatibility runtime must not replace server order authority');

requireTrue(buyerSizeFit.includes('const source = extras(product).size_chart'), 'buyer size guide must come from the product record');
requireTrue(buyerSizeFit.includes("link.style.display = 'none'"), 'buyer must hide size guide when a product has no persisted size chart');
requireTrue(buyerSizeFit.includes("config ? config.title : 'Таблица размеров'"), 'product size CTA must compactly expose fit or size table');
requireTrue(buyerSizeFit.includes("['Маломерит'"), 'buyer must explain small sizing');
requireTrue(buyerSizeFit.includes("['Размер в размер'"), 'buyer must explain true-to-size sizing');
requireTrue(buyerSizeFit.includes("['Большемерит'"), 'buyer must explain large sizing');
requireTrue(!buyerSizeFit.includes("{ size: 'XS'"), 'buyer runtime itself must not carry a universal clothing table');
requireTrue(!buyerSizeFit.includes("{ size: '36', val:"), 'buyer runtime itself must not carry a universal shoe table');

requireTrue(marketplace.includes('const sourceKey = variant.stock_pool_id'), 'existing catalog stock display must keep physical-pool deduplication');
requireTrue(marketplace.includes('getExactProductVariant(product, size, color)'), 'existing buyer availability must stay exact-variant based');

requireTrue(sellerCss.includes('.dz-size-behavior-option.is-selected'), 'seller behavior selection must keep canonical state styling');
requireTrue(sellerCss.includes('.dz-size-chart-editor-table'), 'seller size table styling must remain available');
requireTrue(sellerCss.includes('.dz-legacy-inventory'), 'legacy inventory migration must keep a visible warning surface');
requireTrue(buyerCss.includes('.dz-size-fit-map-item.is-selected'), 'buyer fit recommendation selected state must remain available');
requireTrue(stockCss.includes('[data-shared-stock-pool="1"]'), 'shared-pool cart state must have an explicit UI marker');
requireTrue(productCss.includes('.dz-product-size-option'), 'canonical PDP must own buyer size controls');
requireTrue(productCss.includes('.dz-product-color-option'), 'canonical PDP must own buyer color controls');

for (const source of [seller, buyerSizeFit, buyerStockPools]) {
    requireTrue(!source.includes('new MutationObserver'), 'size/stock compatibility owners must not add MutationObserver polling');
}
for (const source of [seller, dirtyGuard, buyerSizeFit, buyerStockPools]) {
    requireTrue(!source.includes('setInterval('), 'size/stock compatibility must not add recurring timers');
    requireTrue(!source.includes('service_role'), 'frontend compatibility must not contain privileged credentials');
}

console.log('STAGE16_5_INVENTORY_SIZE_FIT_REGRESSION_OK');
