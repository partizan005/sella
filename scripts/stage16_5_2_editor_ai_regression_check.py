from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"STAGE16_5_2_3_REGRESSION: {message}")


composition = read("webapp/js/frontend-composition.js") + "\n" + read("webapp/js/frontend-core-composition.js")
editor = read("webapp/js/stage16-5-2-editor-canonical.js")
css = read("webapp/css/stage16-5-2-editor-canonical.css")
api = read("bot/api.py")
workflow = read(".github/workflows/dz-regression.yml")

require("const DZ_STAGE16_5_BUILD = 'SUPERADMIN2B.0'" in composition, "composition cache build is not SUPERADMIN2B.0")
require("stage16-5-2-editor-canonical.js" in composition, "canonical editor is not loaded by composition")
require("data-dz-stage16-5-2-editor-loader" in composition, "canonical editor loader identity is missing")
require("stage16-5-2-editor-canonical.css" in composition, "canonical editor CSS is not preloaded by composition")
require("data-dz-stage16-5-2-style" in composition, "canonical editor CSS loader identity is missing")

require("const BUILD = '16.5.4'" in editor, "canonical editor behavior build is not 16.5.4")
require("dzv-editor" in editor and "dzv-block" in editor, "canonical size/color editor is missing")
require("picker.type = 'color'" in editor and "Например: Молочный" in editor, "admin-style custom color picker is missing")
require("COMMON_COLORS" in editor and "SIZE_SCHEMES" in editor, "category-aware size/color choices are missing")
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

require("--nevo-system-surface-2" in css and "--surface-2" in css, "canonical dark fill token is missing")
require("var(--surface2," not in css, "broken surface2 token alias returned")
require(".dzv-choice" in css and "background: var(--dzv-fill)" in css and "color: var(--dzv-text)" in css, "size/color choice contrast owner is missing")
require(".dz-size-behavior-options" in css and "flex-direction: column" in css, "size behavior is not a Telegram grouped list")
require(".dz-size-behavior-option.is-selected::before" in css and "content: '✓'" in css, "selected size behavior needs a Telegram checkmark")
require(".swe-characteristic-input" in css and "background: transparent !important" in css, "characteristics still use nested input pills")
require('input[type="checkbox"]:not(:checked)' in css and "#39393d" in css, "dark OFF switch state is not explicit")
require('input[type="checkbox"]:checked' in css and "background: var(--dzv-green) !important" in css, "dark ON switch state is not canonical green")
require(".swp-danger-zone .swp-delete-button" in css, "delete action lacks cascade-safe destructive row selector")
require("background: var(--dzv-surface) !important" in css, "delete action is not on a neutral Telegram surface")
require("background-image: none !important" in css, "delete action may inherit a tinted background layer")
require("max-height: 52px !important" in css and "color: var(--dzv-red) !important" in css, "delete action is not a compact red-text row")
require(".swp-save-button" in css, "single primary save action styling is missing")
require(".swe-variant-editor" in css and "display: none !important" in css, "legacy visible variant owners are not hidden")

start = api.find('gemini_model =')
end = api.find('if len(text) > 1600:', start)
require(start >= 0 and end > start, "Gemini provider block not found")
gemini = api[start:end]
require('gemini-3.6-flash' in gemini, "Gemini 3.6 Flash default is missing")
require('"thinkingConfig"' not in gemini, "legacy thinkingConfig remains in AI provider block")
require("thinkingBudget" not in gemini, "legacy numeric thinkingBudget remains in AI provider block")
require('"temperature"' not in gemini, "legacy temperature override remains in Gemini 3.6 request")
require(('"maxOutputTokens"' in gemini or '"max_output_tokens"' in gemini), "bounded Gemini output limit is missing")
require(('generateContent' in gemini or '/v1beta/interactions' in gemini), "supported Gemini provider endpoint is missing")

require("Stage 16.5.2–16.5.4 canonical editor regression" in workflow, "CI canonical editor regression step is missing")
require("stage16-5-2-editor-canonical.js" in workflow, "CI JavaScript syntax check misses canonical editor")

print("STAGE16_5_2_3_EDITOR_AI_REGRESSION_OK")
