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
path.write_text(text.replace(marker, addition, 1), encoding='utf-8')
print('UI18E_PASS::stale-ui17-contract-aligned')
