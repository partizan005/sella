#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.." || exit 1
python3 scripts/ui18e_function_span_fix.py || exit 1
python3 scripts/ui18e_contract_expectation_fix.py || exit 1
python3 scripts/ui18e_test_harness_fix.py || exit 1
python3 scripts/ui18e_pdp_return_fix.py || exit 1
python3 scripts/ui18e_storefront_promo_fix.py || exit 1
python3 scripts/ui18e_architecture_contract_fix.py || exit 1
python3 scripts/ui18e_residue_fix.py || exit 1
python3 scripts/ui18e_diff_clean_fix.py || exit 1
if python3 scripts/ui18e_vercel_patch_gate.py; then
  files=(
    scripts/ui18e_retire_legacy_home_patch.py
    scripts/stage17_6b4_early_buyer_design_retirement_regression_check.py
    webapp/index.html
    webapp/css/dz-home-v2.css
    webapp/css/nevo-native-home-search.css
    webapp/css/dz-catalog-hub-v2.css
    webapp/css/dz-home-v2-interactions.css
    webapp/js/dz-home-v2.js
    webapp/js/dz-stores-routing.js
    webapp/js/marketplace-app.js
    webapp/js/dz-storefront-v2.js
    webapp/js/dz-storefront-pdp-return.js
    tests/unit/ui17-home-v2-contract.test.js
    tests/unit/ui18c-stores-routing.test.js
    tests/unit/ui18e-storefront-composition.test.js
    tests/unit/ui18e-storefront-interactions.test.js
    tests/unit/ui18e-storefront-routing-integration.test.js
  )
  echo 'UI18E_FINAL_HASHES_BEGIN'
  for f in "${files[@]}"; do
    printf 'UI18E_HASH|%s|' "$f"
    sha256sum "$f" | awk '{printf "%s|", $1}'
    git hash-object "$f"
  done
  echo 'UI18E_FINAL_HASHES_END'

  # Temp-branch transport only: publish byte-identical GREEN artifacts so the
  # connector can import them without reconstructing large files from logs.
  export_dir='webapp/__ui18e_export__'
  rm -rf "$export_dir"
  mkdir -p "$export_dir"
  : > "$export_dir/manifest.txt"
  i=0
  for f in "${files[@]}"; do
    i=$((i + 1))
    printf -v idx '%02d' "$i"
    out="${idx}-$(basename "$f")"
    cp "$f" "$export_dir/$out"
    printf '%s|%s\n' "$out" "$f" >> "$export_dir/manifest.txt"
  done
  echo 'UI18E_EXPORT_READY'
  exit 0
fi
echo '--- UI18E PATCHED SOURCE DIAGNOSTIC 3330-3440 ---'
nl -ba webapp/js/marketplace-app.js | sed -n '3330,3440p'
exit 1
