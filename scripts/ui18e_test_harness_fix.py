from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / 'scripts/ui18e_retire_legacy_home_patch.py'
text = path.read_text(encoding='utf-8')
end_marker = "print('UI18E legacy Home source patch completed')"
addition = r'''# Proven baseline test-harness regression: the fake PLP adapter must implement
# the newest sort that the test itself asserts.
rel = 'tests/unit/ui18e-storefront-interactions.test.js'
text = read(rel)
old = """      if (state.filters && state.filters.onlyDiscount) out=out.filter(item => Number(item.previous_price)>Number(item.price));
      if (state.sortBy==='price_asc') out=out.slice().sort((a,b)=>Number(a.price)-Number(b.price));"""
new = """      if (state.filters && state.filters.onlyDiscount) out=out.filter(item => Number(item.previous_price)>Number(item.price));
      if (state.sortBy==='newest') out=out.slice().sort((a,b)=>String(b.created_at||'').localeCompare(String(a.created_at||'')));
      if (state.sortBy==='price_asc') out=out.slice().sort((a,b)=>Number(a.price)-Number(b.price));"""
text = replace_once(text, old, new, 'Storefront interactions mock newest sort contract')
write(rel, text)

# Proven baseline source-test drift: Stores routing already resolves the canonical
# Storefront controller through storefrontController(), but the static test still
# requires a direct controller symbol inside each function body. Parse the actual
# bounded function body and assert the helper contract instead.
rel = 'tests/unit/ui18e-storefront-routing-integration.test.js'
text = read(rel)
old_body = """function body(name) {
  const start = source.indexOf(`function ${name}(`);
  assert.notEqual(start, -1, `${name} must exist`);
  const next = source.indexOf('\\nasync function ', start + 1);
  return source.slice(start, next === -1 ? source.length : next);
}"""
new_body = """function body(name) {
  const start = source.indexOf(`function ${name}(`);
  assert.notEqual(start, -1, `${name} must exist`);
  const brace = source.indexOf('{', start);
  assert.notEqual(brace, -1, `${name} must have a body`);
  let depth = 0;
  for (let index = brace; index < source.length; index += 1) {
    if (source[index] === '{') depth += 1;
    else if (source[index] === '}') {
      depth -= 1;
      if (depth === 0) return source.slice(start, index + 1);
    }
  }
  throw new Error(`${name} body is not balanced`);
}"""
text = replace_once(text, old_body, new_body, 'Stores routing bounded function parser')
text = replace_once(
    text,
    """test('UI18C opens the dedicated UI18E storefront after shop catalog load', () => {
  const open = body('openStorefront');
  assert.match(open, /DZ_STOREFRONT_V2_CONTROLLER/);
  assert.match(open, /\\.open\\s*\\(/);
  assert.match(open, /_currentShop\\s*\\|\\|\\s*store/);
});""",
    """test('UI18C opens the dedicated UI18E storefront after shop catalog load', () => {
  assert.match(source, /function storefrontController\\(\\)\\s*\\{\\s*return rootRef\\.DZ_STOREFRONT_V2_CONTROLLER \\|\\| null;/, 'routing helper resolves the canonical Storefront controller');
  const open = body('openStorefront');
  assert.match(open, /ensureStorefrontRuntime\\(\\)/, 'Storefront readiness is resolved before open');
  assert.match(open, /\\.open\\s*\\(/);
  assert.match(open, /_currentShop\\s*\\|\\|\\s*store/);
});""",
    'Stores routing open integration contract'
)
text = replace_once(
    text,
    """test('returning from storefront hides UI18E before restoring Stores Index', () => {
  const back = body('returnFromStorefront');
  assert.match(back, /DZ_STOREFRONT_V2_CONTROLLER/);
  assert.match(back, /\\.hide\\s*\\(/);
  assert.ok(back.indexOf('.hide') < back.indexOf('showStoresPage'), 'storefront hides before Stores is shown');
});""",
    """test('returning from storefront hides UI18E before restoring Stores Index', () => {
  const back = body('returnFromStorefront');
  assert.match(back, /storefrontController\\(\\)/, 'return path resolves the canonical Storefront helper');
  assert.match(back, /\\.hide\\s*\\(/);
  assert.ok(back.indexOf('.hide') < back.indexOf('showStoresPage'), 'storefront hides before Stores is shown');
});""",
    'Stores routing return integration contract'
)
write(rel, text)

'''
if text.count(end_marker) != 1:
    raise SystemExit('UI18E test-harness fixer: patch completion marker missing')
path.write_text(text.replace(end_marker, addition + end_marker, 1), encoding='utf-8')
print('UI18E_PASS::storefront-test-harnesses-aligned')
