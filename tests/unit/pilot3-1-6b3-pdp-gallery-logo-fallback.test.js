'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '../..');
function source(rel) {
  return fs.readFileSync(path.join(ROOT, rel), 'utf8');
}

function identityRuntime() {
  const code = source('webapp/js/dz-seller-identity.js');
  const sandbox = {
    URL,
    window: {
      location: { origin: 'https://dz.example' },
      safeHttpsUrl(value) {
        const url = new URL(String(value), 'https://dz.example');
        return url.protocol === 'https:' ? url.href : '';
      },
      DZ_ICONS: {
        create() {
          return { setAttribute() {} };
        }
      }
    },
    document: {}
  };
  vm.createContext(sandbox);
  vm.runInContext(code, sandbox);
  return sandbox.window;
}

test('PILOT-3.1.6B.3 rejects legacy non-URL seller logo values before media rendering', () => {
  const runtime = identityRuntime();
  const identity = runtime.DZ_SELLER_IDENTITY;

  assert.equal(identity.build, 'PILOT3.1.6B.3');
  assert.deepEqual(
    JSON.parse(JSON.stringify(identity.resolve({ shop_name: 'Leroi Men', logo: 'да' }))),
    { kind: 'initial', text: 'LM' }
  );
  assert.deepEqual(
    JSON.parse(JSON.stringify(identity.resolve({ shop_name: 'Leroi Men', logo: '/legacy-logo.png' }))),
    { kind: 'initial', text: 'LM' }
  );
  const valid = identity.resolve({
    shop_name: 'My magazine',
    logo: 'https://cdn.example/logo.png'
  });
  assert.equal(valid.kind, 'image');
  assert.equal(valid.url, 'https://cdn.example/logo.png');
});

test('PILOT-3.1.6B.3 binds image errors before assigning seller logo src', () => {
  const identity = source('webapp/js/dz-seller-identity.js');
  const handler = identity.indexOf("image.addEventListener('error'");
  const src = identity.indexOf('image.src = resolved.url');
  assert.ok(handler >= 0);
  assert.ok(src > handler);
});

test('PILOT-3.1.6B.3 retires per-photo aspect mutation from canonical PDP runtime', () => {
  const product = source('webapp/js/dz-buyer-product.js');

  assert.match(product, /const BUILD = 'PILOT3\.1\.6B\.3'/);
  assert.match(product, /frame\.style\.removeProperty\('aspect-ratio'\)/);
  assert.match(product, /frame\.dataset\.dzHeroViewport = 'stable'/);
  assert.doesNotMatch(product, /naturalWidth/);
  assert.doesNotMatch(product, /videoWidth/);
  assert.doesNotMatch(product, /frame\.style\.aspectRatio =/);
  assert.doesNotMatch(product, /dzHeroAspectBound/);
});

test('PILOT-3.1.6B.3 gives every PDP slide one stable uncropped viewport with no inter-slide gap', () => {
  const css = source('webapp/css/dz-buyer-product.css');

  assert.match(css, /\.dz-product-media-frame \{[\s\S]*aspect-ratio:4 \/ 5;/);
  assert.match(css, /\.dz-product-media-frame \.photo-slider \{[\s\S]*display:flex;[\s\S]*gap:0;/);
  assert.match(css, /\.dz-product-media-frame \.photo-slide \{[\s\S]*flex:0 0 calc\(100% \+ 1px\);[\s\S]*min-width:calc\(100% \+ 1px\);[\s\S]*max-width:calc\(100% \+ 1px\);[\s\S]*margin-right:-1px;[\s\S]*overflow:hidden;/);
  assert.match(css, /\.dz-product-media-frame img,[\s\S]*\.dz-product-media-frame video \{[\s\S]*width:100%;[\s\S]*height:100%;[\s\S]*max-height:none;[\s\S]*object-fit:contain !important;/);
});

test('PILOT-3.1.6B.3 refreshes identity and PDP cache owners', () => {
  const html = source('webapp/index.html');
  const frontend = source('webapp/js/frontend-composition.js');
  const core = source('webapp/js/frontend-core-composition.js');

  assert.match(html, /dz-seller-identity\.js\?v=PILOT3\.1\.6B\.3/);
  assert.match(html, /frontend-composition\.js\?v=PILOT3\.1\.6B\.6/);
  assert.match(frontend, /const BUILD = 'PILOT3\.1\.6B\.6'/);
  assert.match(core, /DZ_BUYER_PRODUCT_BUILD = 'PILOT3\.1\.6B\.6'/);
});
