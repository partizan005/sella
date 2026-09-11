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
  echo 'UI18E_EXPORT_PUSH_DRY_RUN_BEGIN'
  git push --dry-run origin HEAD:refs/heads/tmp/ui18e-vercel-export-check
  rc=$?
  echo "UI18E_EXPORT_PUSH_DRY_RUN_EXIT=$rc"
  exit $rc
fi
echo '--- UI18E PATCHED SOURCE DIAGNOSTIC 3330-3440 ---'
nl -ba webapp/js/marketplace-app.js | sed -n '3330,3440p'
exit 1
