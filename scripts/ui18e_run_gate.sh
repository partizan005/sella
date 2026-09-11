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
  target='webapp/js/marketplace-app.js'
  echo 'UI18E_MARKETPLACE_B64_BEGIN'
  base64 -w0 "$target" | fold -w 12000 | awk '{printf "UI18E_MKT_CHUNK|%03d|%s\n", NR, $0}'
  echo 'UI18E_MARKETPLACE_B64_END'
  printf 'UI18E_MARKETPLACE_GIT_SHA|'
  git hash-object "$target"
  exit 0
fi
exit 1
