const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const css=fs.readFileSync(path.join(__dirname,'../../webapp/css/dz-storefront-v2.css'),'utf8');

test('storefront sheets are native bottom sheets with safe-area actions',()=>{
 assert.match(css,/\.dz-storefront-v2-sheet-overlay[\s\S]*position:\s*fixed/);
 assert.match(css,/\.dz-storefront-v2-sheet[\s\S]*border-radius:\s*22px\s+22px\s+0\s+0/);
 assert.match(css,/\.dz-storefront-v2-sheet-body[\s\S]*overflow-y:\s*auto/);
 assert.match(css,/\.dz-storefront-v2-sheet-actions[\s\S]*env\(safe-area-inset-bottom/);
 assert.match(css,/\.dz-storefront-v2-filter-option\[aria-pressed="true"\]/);
});
