from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"STAGE16_5_2_REGRESSION: {message}")


runtime = read("webapp/js/runtime-stability.js")
editor = read("webapp/js/stage16-5-2-editor-canonical.js")
css = read("webapp/css/stage16-5-2-editor-canonical.css")
api = read("bot/api.py")
workflow = read(".github/workflows/nevo-regression.yml")

require("const DZ_STAGE16_5_BUILD = '16.5.2'" in runtime, "runtime cache build is not 16.5.2")
require("stage16-5-2-editor-canonical.js" in runtime, "canonical editor is not loaded by runtime")
require("data-dz-stage16-5-2-editor-loader" in runtime, "canonical editor loader identity is missing")

require("const BUILD = '16.5.2'" in editor, "canonical editor build is not pinned")
require("dzv-editor" in editor and "dzv-block" in editor, "canonical size/color editor is missing")
require("picker.type = 'color'" in editor and "Например: Молочный" in editor, "admin-style custom color picker is missing")
require("COMMON_COLORS" in editor and "COMMON_SIZES" in editor, "common size/color choices are missing")
require("Общий остаток" in editor, "technical no-size/no-color stock label is not normalized")
require("[data-dz-legacy-inventory]" in editor, "legacy inventory awareness is missing")
require("markLegacyDirty" in editor and "dzvLegacyDirty" in editor, "legacy edits are not fail-closed")
require(".dz-legacy-start" in editor, "explicit legacy distribution action is not observed")
require("event.stopImmediatePropagation()" in editor, "legacy unsafe save is not blocked")
require(".swe-variant-editor" in editor and ".remove()" in editor, "old visible variant owner is not retired")
require("new MutationObserver" not in editor, "canonical editor must not use MutationObserver")
require("setInterval(" not in editor, "canonical editor must not use recurring timers")
require("service_role" not in editor.lower(), "frontend must not contain privileged credentials")
require("supabase" not in editor.lower(), "canonical editor must remain backend-only")

require(".dz-size-behavior-options" in css and "flex-direction: column" in css, "size behavior is not a Telegram grouped list")
require(".dz-size-behavior-option.is-selected::before" in css and "content: '✓'" in css, "selected size behavior needs a Telegram checkmark")
require(".swe-characteristic-input" in css and "background: transparent !important" in css, "characteristics still use nested input pills")
require(".swp-delete-button" in css and "background: var(--dzv-surface)" in css, "delete action is not a compact destructive row")
require(".swp-save-button" in css, "single primary save action styling is missing")
require(".swe-variant-editor" in css and "display: none !important" in css, "legacy visible variant owners are not hidden")

start = api.find('gemini_model =')
end = api.find('text, finish_reason = extract_candidate_text', start)
require(start >= 0 and end > start, "Gemini request block not found")
gemini = api[start:end]
require('gemini-3.6-flash' in gemini, "Gemini 3.6 Flash default is missing")
require('"thinkingLevel": "low"' in gemini, "Gemini 3.6 thinkingLevel migration is missing")
require("thinkingBudget" not in gemini, "legacy numeric thinkingBudget remains in Gemini request")
require('"temperature"' not in gemini, "legacy temperature override remains in Gemini 3.6 request")
require('"maxOutputTokens"' in gemini, "bounded Gemini output limit is missing")

require("Stage 16.5.2 canonical editor and AI regression" in workflow, "CI Stage 16.5.2 regression step is missing")
require("stage16-5-2-editor-canonical.js" in workflow, "CI JavaScript syntax check misses canonical editor")

print("STAGE16_5_2_EDITOR_AI_REGRESSION_OK")
