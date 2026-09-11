from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / 'scripts/ui18e_retire_legacy_home_patch.py'
text = path.read_text(encoding='utf-8')
marker = """rel = 'tests/unit/ui17-home-v2-contract.test.js'
text = read(rel)
"""
addition = """rel = 'tests/unit/ui17-home-v2-contract.test.js'
text = read(rel)
text = replace_once(
    text,
    \"assert.equal(home.BUILD, 'UI18B.0', 'Home V2 runtime must expose the UI18B build');\",
    \"assert.equal(home.BUILD, 'UI18B.2', 'Home V2 runtime must expose the current UI18B build');\",
    'Home V2 current build contract'
)
text = replace_once(
    text,
    \"assert.match(style, /\\\\.dz-home-audience\\\\s*\\\\{[^}]*min-height:\\\\s*46px;[^}]*gap:\\\\s*4px;[^}]*padding:\\\\s*4px;[^}]*border-radius:\\\\s*18px;/, 'audience rail uses the spacious rounded reference geometry');\",
    \"assert.match(style, /\\\\.dz-home-audience\\\\s*\\\\{[^}]*min-height:\\\\s*48px;[^}]*gap:\\\\s*4px;[^}]*padding:\\\\s*4px;[^}]*border-radius:\\\\s*22px;/, 'audience rail uses the approved UI18B.2 geometry');\",
    'Home audience rail current geometry contract'
)
text = replace_once(
    text,
    \"assert.match(style, /\\\\.dz-home-audience-option\\\\s*\\\\{[^}]*min-height:\\\\s*38px;[^}]*border-radius:\\\\s*15px;/, 'audience pill uses the spacious rounded reference geometry');\",
    \"assert.match(style, /\\\\.dz-home-audience-option\\\\s*\\\\{[^}]*min-height:\\\\s*40px;[^}]*border-radius:\\\\s*18px;/, 'audience pill uses the approved UI18B.2 geometry');\",
    'Home audience pill current geometry contract'
)
text = replace_once(
    text,
    \"assert.match(trustItemRule[1], /border-radius:\\\\s*16px/, 'trust shortcuts use the reference rounded tile geometry');\",
    \"assert.match(trustItemRule[1], /border-radius:\\\\s*0/, 'trust shortcuts use the approved tile-free UI18B.2 treatment');\",
    'Home trust item radius contract'
)
text = replace_once(
    text,
    \"assert.match(trustItemRule[1], /background:\\\\s*var\\\\(--dz-home-surface-strong\\\\)/, 'trust shortcuts use the scoped Home surface');\",
    \"assert.match(trustItemRule[1], /background:\\\\s*transparent/, 'trust shortcuts keep the approved tile-free surface');\",
    'Home trust item background contract'
)
text = replace_once(text, \"assert.match(trustIconRule[1], /width:\\\\s*32px/);\", \"assert.match(trustIconRule[1], /width:\\\\s*40px/);\", 'Home trust icon width contract')
text = replace_once(text, \"assert.match(trustIconRule[1], /height:\\\\s*32px/);\", \"assert.match(trustIconRule[1], /height:\\\\s*40px/);\", 'Home trust icon height contract')
text = replace_once(
    text,
    \"assert.match(trustIconRule[1], /background:\\\\s*transparent/, 'trust glyphs must not sit on colored inner tiles');\",
    \"assert.match(trustIconRule[1], /background:\\\\s*var\\\\(--dz-home-blue-soft\\\\)/, 'trust glyphs use the approved UI18B.2 icon container');\",
    'Home trust icon background contract'
)
text = replace_once(
    text,
    \"assert.match(style, /\\\\.dz-home-trust-icon svg\\\\s*\\\\{[^}]*width:\\\\s*24px;[^}]*height:\\\\s*24px;/, 'trust glyphs use the larger reference scale');\",
    \"assert.match(style, /\\\\.dz-home-trust-icon svg\\\\s*\\\\{[^}]*width:\\\\s*26px;[^}]*height:\\\\s*26px;/, 'trust glyphs use the approved UI18B.2 scale');\",
    'Home trust glyph scale contract'
)
text = replace_once(
    text,
    \"assert.match(style, /\\\\.notification-trigger svg\\\\s*\\\\{[^}]*width:\\\\s*24px;[^}]*height:\\\\s*24px;[^}]*stroke-width:\\\\s*1\\\\.55;[^}]*transform:\\\\s*scale\\\\(1\\\\.33,\\\\s*1\\\\.11\\\\);[^}]*transform-origin:\\\\s*center;/, 'bell receives measured two-axis path-bound and stroke compensation inside the common 24px box');\",
    \"assert.match(style, /\\\\.notification-trigger svg\\\\s*\\\\{[^}]*width:\\\\s*28px;[^}]*height:\\\\s*28px;[^}]*stroke-width:\\\\s*1\\\\.6;[^}]*transform:\\\\s*none;[^}]*transform-origin:\\\\s*center;/, 'bell uses the approved UI18B.2 reference geometry');\",
    'Home notification bell geometry contract'
)
text = replace_once(
    text,
    \"assert.match(composition, /const BUILD\\\\s*=\\\\s*['\\\"]17\\\\.7\\\\.24['\\\"]/);\",
    \"assert.match(composition, /const BUILD\\\\s*=\\\\s*['\\\"]17\\\\.7\\\\.27['\\\"]/);\",
    'frontend composition current build contract'
)
text = replace_once(
    text,
    \"assert.match(composition, /DZ_HOME_V2_BUILD\\\\s*=\\\\s*['\\\"]UI18B\\\\.0['\\\"]/);\",
    \"assert.match(composition, /DZ_HOME_V2_BUILD\\\\s*=\\\\s*['\\\"]UI18B\\\\.2['\\\"]/);\",
    'frontend composition Home V2 build contract'
)
"""
if text.count(marker) != 1:
    raise SystemExit('UI18E contract fixer: expected test marker once')
text = text.replace(marker, addition, 1)

end_marker = "print('UI18E legacy Home source patch completed')"
composition_fix = r'''# Proven baseline regression: composition ordering test must assert the callback chain,
# not lexical order of nested function definitions.
rel = 'tests/unit/ui18e-storefront-composition.test.js'
text = read(rel)
old = """test('Storefront V2 is ready before Stores routing can open a shop', () => {
  const storefront = source.indexOf("'./js/dz-storefront-v2.js?v='");
  const bridge = source.indexOf("'./js/dz-storefront-pdp-return.js?v='");
  const routing = source.indexOf("'./js/dz-stores-routing.js?v='");
  assert.ok(storefront >= 0, 'storefront runtime is composed');
  assert.ok(bridge > storefront, 'PDP return bridge loads after storefront runtime');
  assert.ok(routing > bridge, 'Stores routing loads only after UI18E runtime + bridge');
});"""
new = """test('Storefront V2 is ready before Stores routing can open a shop', () => {
  const runtimeStart = source.indexOf("const existingRuntime = document.querySelector('script[data-dz-storefront-v2]')");
  const bridgeStart = source.indexOf('const loadBridge = function ()');
  const storesStart = source.indexOf('function loadDzStoresIndex()');
  assert.ok(runtimeStart >= 0, 'storefront runtime loader is composed');
  assert.ok(bridgeStart >= 0 && bridgeStart < runtimeStart, 'PDP bridge loader is declared for the storefront runtime callback');
  const runtimeBody = source.slice(runtimeStart, storesStart);
  assert.match(runtimeBody, /\.\/js\/dz-storefront-v2\.js\?v=/, 'storefront runtime asset is composed');
  assert.match(runtimeBody, /\{ async: false, load: loadBridge, error: fail \}/, 'storefront runtime must load the PDP bridge before readiness');
  const bridgeBody = source.slice(bridgeStart, runtimeStart);
  assert.match(bridgeBody, /\.\/js\/dz-storefront-pdp-return\.js\?v=/, 'PDP return bridge is composed by the bridge loader');
  assert.match(bridgeBody, /load: function \(\) \{ finish\(window\.DZ_STOREFRONT_V2_CONTROLLER\); \}/, 'bridge load completes Storefront readiness');
  assert.match(source, /const loadStorefrontThenRouting = function \(\) \{\s*loadDzStorefrontV2\(loadRouting\);\s*\};/, 'Stores routing is passed as the Storefront readiness callback');
});"""
text = replace_once(text, old, new, 'Storefront composition callback-order contract')
write(rel, text)

'''
if text.count(end_marker) != 1:
    raise SystemExit('UI18E contract fixer: patch completion marker missing')
path.write_text(text.replace(end_marker, composition_fix + end_marker, 1), encoding='utf-8')
print('UI18E_PASS::stale-ui17-and-composition-contracts-aligned')
