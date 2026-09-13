#!/usr/bin/env python3
from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "d9d32cf4b502ea90ac18d0d96aa932cee2df2dbd"

EXPECTED_BLOBS = {
    "webapp/index.html": "925df4ae1614f2bb37c60cb337f0c49d1ebcb307",
    "webapp/js/runtime-stability.js": "9b11076791cae2c12a37e3a8dce87435c490a185",
    "webapp/css/runtime-stability.css": "68359cc587022d54dd037801ff99aece2b1223c6",
    "webapp/css/nevo-native-home-search.css": "5681f16b6bbb278e43a9d3390fde1651388682de",
    "webapp/css/dz-home-v2.css": "041886766cd8b7e07bfa2e2f0c61b552f3f3679b",
    "webapp/js/marketplace-app.js": "d0e1410cd5c5df0c899d773fd3926ddca73dfca7",
    "webapp/js/frontend-composition.js": "d5c508d19f7d948ebe76e6c5485cb24b275775be",
    "tests/unit/ui17-notifications-topbar-contract.test.js": "ec29286eb3c5e10a309d30dcd03403cbe46a8bff",
    "webapp/css/dz-launch-loading.css": "2dc717405fbfe72d104f69a04784055a38571664",
}

MARKER = "DZLT.3"


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True)


def blob_sha(path: str) -> str:
    return git("hash-object", path).strip()


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def write(path: str, content: str) -> None:
    (ROOT / path).write_text(content, encoding="utf-8")


def reference(path: str) -> str:
    return git("show", f"{REFERENCE}:{path}")


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one literal anchor, found {count}")
    return text.replace(old, new, 1)


def regex_once(text: str, pattern: str, replacement, label: str, flags: int = re.S) -> str:
    updated, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        raise RuntimeError(f"{label}: expected one regex anchor, found {count}")
    return updated


def already_applied() -> bool:
    index = read("webapp/index.html")
    runtime = read("webapp/js/runtime-stability.js")
    home = read("webapp/css/dz-home-v2.css")
    return (
        MARKER in index
        and "function scheduleFirstLaunchHaptic()" in runtime
        and "function syncAdaptiveTopbar()" in runtime
        and "height: 52px;" in home
        and "width: 44px;" in home
        and not (ROOT / "webapp/css/dz-launch-loading.css").exists()
    )


def verify_baseline() -> None:
    mismatches = []
    for path, expected in EXPECTED_BLOBS.items():
        target = ROOT / path
        if not target.exists():
            mismatches.append(f"{path}: missing")
            continue
        actual = blob_sha(path)
        if actual != expected:
            mismatches.append(f"{path}: {actual} != {expected}")
    if mismatches:
        raise RuntimeError("UI18E baseline mismatch:\n" + "\n".join(mismatches))


def extract_tag(source: str, tag_id: str, tag: str) -> str:
    match = re.search(
        rf'(<{tag}\s+id="{re.escape(tag_id)}"[\s\S]*?</{tag}>)',
        source,
        flags=re.S,
    )
    if not match:
        raise RuntimeError(f"reference tag not found: {tag}#{tag_id}")
    return match.group(1)


def patch_index() -> None:
    current = read("webapp/index.html")
    old_reference = reference("webapp/index.html")

    fallback = extract_tag(old_reference, "nevo-critical-runtime-fallback", "script")
    splash_style = extract_tag(old_reference, "nevo-local-splash-style", "style")

    current = regex_once(
        current,
        r'<script id="nevo-critical-runtime-fallback">[\s\S]*?</script>',
        lambda _: fallback,
        "critical runtime fallback",
    )
    current = regex_once(
        current,
        r'<style id="nevo-local-splash-style">[\s\S]*?</style>',
        lambda _: splash_style,
        "critical splash style",
    )
    desired_splash = (
        '    <div id="nevoBootSplash" role="status" aria-label="DZ загружается">\n'
        '        <div class="nevo-splash-card">\n'
        '            <div class="nevo-splash-mark" aria-hidden="true">DZ</div>\n'
        '        </div>\n'
        '    </div>'
    )
    current = regex_once(
        current,
        r'    <div id="nevoBootSplash" role="status" aria-label="DZ загружается">[\s\S]*?\n    </div>\n\n\n    <div id="app">',
        desired_splash + '\n\n\n    <div id="app">',
        "splash markup",
    )

    current = replace_once(
        current,
        './css/runtime-stability.css?v=3C.34.0',
        f'./css/runtime-stability.css?v={MARKER}',
        "runtime stylesheet cache key",
    )
    current = replace_once(
        current,
        './css/nevo-native-home-search.css?v=3C.34.0',
        f'./css/nevo-native-home-search.css?v={MARKER}',
        "home shell stylesheet cache key",
    )
    current = replace_once(
        current,
        './js/runtime-stability.js?v=3C.34.0',
        f'./js/runtime-stability.js?v={MARKER}',
        "runtime script cache key",
    )
    write("webapp/index.html", current)


def patch_runtime_css() -> None:
    current = read("webapp/css/runtime-stability.css")
    old_reference = reference("webapp/css/runtime-stability.css")
    marker = "/* The no-liquid-glass file is intentionally loaded before this file."
    if marker not in current or marker not in old_reference:
        raise RuntimeError("runtime CSS ownership marker missing")
    reference_head = old_reference.split(marker, 1)[0]
    current_tail = marker + current.split(marker, 1)[1]
    write("webapp/css/runtime-stability.css", reference_head + current_tail)


def patch_home_shell_css() -> None:
    current = read("webapp/css/nevo-native-home-search.css")
    old_reference = reference("webapp/css/nevo-native-home-search.css")
    start = "/* ===== HOME APP BAR ===== */"
    end = "/* ===== NATIVE SEARCH ENTRY ===== */"
    if start not in current or end not in current or start not in old_reference or end not in old_reference:
        raise RuntimeError("home app bar ownership marker missing")
    ref_block = start + old_reference.split(start, 1)[1].split(end, 1)[0]
    current = current.split(start, 1)[0] + ref_block + end + current.split(end, 1)[1]
    write("webapp/css/nevo-native-home-search.css", current)


def patch_home_v2_css() -> None:
    current = read("webapp/css/dz-home-v2.css")
    current = regex_once(
        current,
        r'body\.nevo-native-app \.home-page\.dz-home-v2-ready \.buyer-topbar \{[^}]*\}',
        '''body.nevo-native-app .home-page.dz-home-v2-ready .buyer-topbar {
    position: sticky;
    top: env(safe-area-inset-top, 0px);
    z-index: 24;
    width: 100%;
    height: 52px;
    min-height: 52px;
    max-height: 52px;
    box-sizing: border-box;
    padding: 4px var(--dz-home-inline);
    border: 0;
    border-bottom: 1px solid transparent;
    background: transparent;
    box-shadow: none;
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
    transition: background-color 160ms ease, border-color 160ms ease;
}

body.nevo-native-app .home-page.dz-home-v2-ready .buyer-topbar.is-compact {
    border-bottom-color: var(--dz-home-border);
    background: var(--dz-home-surface);
}''',
        "Home V2 topbar geometry",
    )
    current = regex_once(
        current,
        r'body\.nevo-native-app \.home-page\.dz-home-v2-ready \.buyer-brand-caption\.dz-home-brand-caption-v2 \{[^}]*\}',
        '''body.nevo-native-app .home-page.dz-home-v2-ready .buyer-brand-caption.dz-home-brand-caption-v2 {
    top: 0;
    max-width: 122px;
    color: var(--dz-home-muted);
    font-size: 10px;
    font-weight: 600;
    line-height: 1.22;
    letter-spacing: 0;
    text-transform: none;
    opacity: 1;
    transform: translateX(0);
    transition: opacity 150ms ease, transform 150ms ease;
}

body.nevo-native-app .home-page.dz-home-v2-ready .buyer-topbar.is-compact .buyer-brand-caption {
    opacity: 0;
    transform: translateX(-4px);
}''',
        "Home V2 caption compact state",
    )
    current = regex_once(
        current,
        r'body\.nevo-native-app \.home-page\.dz-home-v2-ready \.buyer-icon-btn \{[^}]*\}',
        '''body.nevo-native-app .home-page.dz-home-v2-ready .buyer-icon-btn {
    width: 44px;
    height: 44px;
    border: 0;
    border-radius: 999px;
    color: var(--dz-home-text);
    background: transparent;
    box-shadow: none;
}''',
        "Home V2 action target",
    )
    anchor = '''body.nevo-native-app .home-page.dz-home-v2-ready .dz-home-top-favorite svg {
    width: 24px;
    height: 24px;
    stroke-width: 1.8;
}'''
    reduced = anchor + '''

@media (prefers-reduced-motion: reduce) {
    body.nevo-native-app .home-page.dz-home-v2-ready .buyer-topbar,
    body.nevo-native-app .home-page.dz-home-v2-ready .buyer-brand-caption {
        transition: none;
    }
}'''
    current = replace_once(current, anchor, reduced, "Home V2 reduced motion")
    write("webapp/css/dz-home-v2.css", current)


def patch_marketplace() -> None:
    current = read("webapp/js/marketplace-app.js")
    current = replace_once(
        current,
        "    requestAnimationFrame(resetBuyerHorizontalViewport);\n}",
        "    requestAnimationFrame(resetBuyerHorizontalViewport);\n"
        "    if (window.NEVO_RUNTIME && typeof window.NEVO_RUNTIME.syncAdaptiveTopbar === 'function')\n"
        "        window.NEVO_RUNTIME.syncAdaptiveTopbar();\n"
        "}",
        "navigation topbar resync",
    )
    current = replace_once(
        current,
        "installCatalogHorizontalGuard();\nresetBuyerHorizontalViewport();\nupdatePage('homePage');",
        "installCatalogHorizontalGuard();\nresetBuyerHorizontalViewport();\napplyTheme();\nupdatePage('homePage');",
        "initial theme before Home reveal",
    )
    current = regex_once(
        current,
        r'// Скрытие строки поиска при скролле вниз, показ при скролле вверх \(как Ozon\)[\s\S]*?\n\}\)\(\);\nrenderOrderHistory\(\);',
        'renderOrderHistory();',
        "retired search scroll owner",
    )
    write("webapp/js/marketplace-app.js", current)


def patch_frontend_composition() -> None:
    current = read("webapp/js/frontend-composition.js")
    current = replace_once(
        current,
        "const DZ_HOME_V2_BUILD = 'UI18B.2';",
        "const DZ_HOME_V2_BUILD = 'UI18E.LAUNCH.1';",
        "Home V2 cache build",
    )
    write("webapp/js/frontend-composition.js", current)


def patch_ui17_contract() -> None:
    current = read("tests/unit/ui17-notifications-topbar-contract.test.js")
    current = replace_once(
        current,
        r"/\.buyer-icon-btn\s*\{[^}]*width:\s*40px;[^}]*height:\s*40px;[^}]*background:\s*transparent;[^}]*box-shadow:\s*none;/",
        r"/\.buyer-icon-btn\s*\{[^}]*width:\s*44px;[^}]*height:\s*44px;[^}]*background:\s*transparent;[^}]*box-shadow:\s*none;/",
        "UI17 action geometry regex",
    )
    current = replace_once(
        current,
        "'tap targets stay 40px without visible tiles'",
        "'tap targets stay 44px without visible tiles'",
        "UI17 action geometry message",
    )
    write("tests/unit/ui17-notifications-topbar-contract.test.js", current)


def verify_result() -> None:
    index = read("webapp/index.html")
    runtime = read("webapp/js/runtime-stability.js")
    runtime_css = read("webapp/css/runtime-stability.css")
    home = read("webapp/css/dz-home-v2.css")
    marketplace = read("webapp/js/marketplace-app.js")

    required = [
        (MARKER in index, "cache marker"),
        ("#2AABEE" in index, "solid blue critical splash"),
        ("dz-launch-seen-v1" in index, "versioned launch session"),
        ("HARD_BOOT_LIMIT_MS = 1600" in index, "head fail-open"),
        ("function scheduleFirstLaunchHaptic()" in runtime, "single haptic scheduler"),
        ("function syncAdaptiveTopbar()" in runtime, "adaptive topbar runtime"),
        ("DZ_LAUNCH_PULSE_STEPS" not in runtime, "legacy haptic ramp retired"),
        ("body.admin-app > :not(#nevoBootSplash)" in runtime_css, "admin boot protection"),
        ("body.superadmin-app > :not(#nevoBootSplash)" in runtime_css, "superadmin boot protection"),
        ("height: 52px;" in home, "52px topbar"),
        ("width: 44px;" in home and "height: 44px;" in home, "44px actions"),
        ("Скрытие строки поиска при скролле вниз" not in marketplace, "legacy scroll owner retired"),
        ("syncAdaptiveTopbar" in marketplace, "navigation resync"),
        (not (ROOT / "webapp/css/dz-launch-loading.css").exists(), "legacy launch CSS removed"),
    ]
    failed = [name for ok, name in required if not ok]
    if failed:
        raise RuntimeError("post-patch verification failed: " + ", ".join(failed))


RUNTIME_JS = '/* DZ shared Mini App runtime stability layer.\n * Internal NEVO_* browser contracts stay for compatibility while DZ is external brand.\n * Launch presentation is bounded independently of Telegram/catalog boot.\n */\n(function () {\n    \'use strict\';\n\n    const LAUNCH_SESSION_KEY = \'dz-launch-seen-v1\';\n    const HARD_BOOT_LIMIT_MS = 1600;\n    const FIRST_LAUNCH_HAPTIC_DELAY_MS = 320;\n    const DZ_MARKETPLACE_BOOT_WAIT_MS = 7000;\n    const root = document.documentElement;\n    const launchState = window.__DZ_LAUNCH_STATE__ || {\n        startedAt: Date.now(),\n        closing: false,\n        revealed: root.classList.contains(\'nevo-runtime-ready\'),\n        hardTimer: null\n    };\n    window.__DZ_LAUNCH_STATE__ = launchState;\n    const startedAt = Number.isFinite(Number(launchState.startedAt))\n        ? Number(launchState.startedAt)\n        : Date.now();\n\n    let bootPromise = null;\n    let marketplaceLaunchWaitConsumed = false;\n    let buyerThemeObserver = null;\n    let hardBootTimer = null;\n    let launchHapticPlayed = false;\n    let launchHapticTimer = null;\n    let adaptiveTopbarHome = null;\n    let adaptiveTopbar = null;\n    let adaptiveTopbarCompact = false;\n    let adaptiveTopbarFrame = null;\n    let adaptiveTopbarBound = false;\n\n    function getLaunchFlags() {\n        let reducedMotion = false;\n        let launchSeen = false;\n        try {\n            reducedMotion = Boolean(\n                window.matchMedia\n                && window.matchMedia(\'(prefers-reduced-motion: reduce)\').matches\n            );\n        }\n        catch (_) { }\n        try {\n            launchSeen = window.sessionStorage.getItem(LAUNCH_SESSION_KEY) === \'1\';\n        }\n        catch (_) { }\n        return { reducedMotion, launchSeen };\n    }\n\n    function launchPolicy() {\n        const { reducedMotion, launchSeen } = getLaunchFlags();\n        return reducedMotion || launchSeen\n            ? { minVisibleMs: 0, exitMs: 160 }\n            : { minVisibleMs: 660, exitMs: 300 };\n    }\n\n    function markLaunchSeen() {\n        try {\n            window.sessionStorage.setItem(LAUNCH_SESSION_KEY, \'1\');\n        }\n        catch (_) { }\n    }\n\n    function applyDzBootstrapBrand() {\n        if (/\\bNEVO\\b|\\bNevo\\b|NEVŌ/i.test(document.title || \'\')) {\n            document.title = String(document.title || \'\')\n                .replace(/NEVŌ/gi, \'DZ\')\n                .replace(/\\bNEVO\\b/gi, \'DZ\');\n        }\n        const splash = document.getElementById(\'nevoBootSplash\');\n        if (!splash)\n            return;\n        splash.setAttribute(\'aria-label\', \'DZ загружается\');\n        const mark = splash.querySelector(\'.nevo-splash-mark, .nevo-runtime-splash-mark\');\n        if (mark)\n            mark.textContent = \'DZ\';\n    }\n\n    function sleep(ms) {\n        return new Promise(resolve => window.setTimeout(resolve, ms));\n    }\n\n    function isMarketplaceSurface() {\n        const pathname = String(window.location && window.location.pathname || \'\').toLowerCase();\n        return pathname === \'/\' || pathname.endsWith(\'/index.html\');\n    }\n\n    function readBuyerThemeToken(name, fallback) {\n        const body = document.body;\n        if (!body || typeof window.getComputedStyle !== \'function\')\n            return fallback;\n        const value = window.getComputedStyle(body).getPropertyValue(name).trim();\n        return value || fallback;\n    }\n\n    function getBuyerThemeChromePalette() {\n        const dark = root.getAttribute && root.getAttribute(\'data-nevo-theme\') === \'dark\';\n        const pageFallback = dark ? \'#11161c\' : \'#f4f6f8\';\n        const surfaceFallback = dark ? \'#1b222a\' : \'#ffffff\';\n        return {\n            page: readBuyerThemeToken(\'--nv-bg\', pageFallback),\n            bottom: readBuyerThemeToken(\'--nv-surface\', surfaceFallback)\n        };\n    }\n\n    function syncBuyerThemeChrome() {\n        if (!isMarketplaceSurface())\n            return;\n        const body = document.body;\n        if (body && !body.classList.contains(\'nevo-native-app\'))\n            return;\n        const palette = getBuyerThemeChromePalette();\n        const metaThemeColor = document.getElementById(\'nevoThemeColorMeta\');\n        if (metaThemeColor)\n            metaThemeColor.setAttribute(\'content\', palette.page);\n        const telegram = window.Telegram && window.Telegram.WebApp;\n        if (!telegram)\n            return;\n        try {\n            if (typeof telegram.setHeaderColor === \'function\')\n                telegram.setHeaderColor(palette.page);\n            if (typeof telegram.setBackgroundColor === \'function\')\n                telegram.setBackgroundColor(palette.page);\n            if (typeof telegram.setBottomBarColor === \'function\')\n                telegram.setBottomBarColor(palette.bottom);\n        }\n        catch (error) {\n            console.warn(\'[runtime] buyer theme chrome sync unavailable:\', error);\n        }\n    }\n\n    function installBuyerThemeChromeSync() {\n        if (!isMarketplaceSurface())\n            return;\n        const sync = () => {\n            if (typeof window.requestAnimationFrame === \'function\')\n                window.requestAnimationFrame(syncBuyerThemeChrome);\n            else\n                window.setTimeout(syncBuyerThemeChrome, 0);\n        };\n        if (typeof MutationObserver === \'function\' && !buyerThemeObserver) {\n            buyerThemeObserver = new MutationObserver(sync);\n            buyerThemeObserver.observe(root, {\n                attributes: true,\n                attributeFilter: [\'data-nevo-theme\']\n            });\n        }\n        if (document.readyState === \'loading\')\n            document.addEventListener(\'DOMContentLoaded\', sync, { once: true });\n        else\n            sync();\n    }\n\n    function homeIsHidden() {\n        if (!adaptiveTopbarHome)\n            return true;\n        if (adaptiveTopbarHome.hidden)\n            return true;\n        if (adaptiveTopbarHome.getAttribute\n            && adaptiveTopbarHome.getAttribute(\'aria-hidden\') === \'true\')\n            return true;\n        if (adaptiveTopbarHome.style && adaptiveTopbarHome.style.display === \'none\')\n            return true;\n        return false;\n    }\n\n    function cacheAdaptiveTopbar() {\n        adaptiveTopbarHome = document.getElementById(\'homePage\');\n        adaptiveTopbar = adaptiveTopbarHome\n            && adaptiveTopbarHome.querySelector\n            && adaptiveTopbarHome.querySelector(\'.buyer-topbar\');\n    }\n\n    function syncAdaptiveTopbar() {\n        if ((!adaptiveTopbarHome || !adaptiveTopbar) && document.readyState !== \'loading\')\n            cacheAdaptiveTopbar();\n        if (!adaptiveTopbarHome || !adaptiveTopbar)\n            return false;\n        if (homeIsHidden()) {\n            adaptiveTopbarCompact = false;\n        }\n        else {\n            const scrollY = Math.max(0, Number(window.scrollY) || 0);\n            if (scrollY >= 28)\n                adaptiveTopbarCompact = true;\n            else if (scrollY <= 8)\n                adaptiveTopbarCompact = false;\n        }\n        adaptiveTopbar.classList.toggle(\'is-compact\', adaptiveTopbarCompact);\n        return adaptiveTopbarCompact;\n    }\n\n    function scheduleAdaptiveTopbarSync() {\n        if ((!adaptiveTopbarHome || !adaptiveTopbar) && document.readyState !== \'loading\')\n            cacheAdaptiveTopbar();\n        if (!adaptiveTopbarHome || !adaptiveTopbar || homeIsHidden())\n            return;\n        if (adaptiveTopbarFrame !== null)\n            return;\n        if (typeof window.requestAnimationFrame === \'function\') {\n            adaptiveTopbarFrame = window.requestAnimationFrame(() => {\n                adaptiveTopbarFrame = null;\n                syncAdaptiveTopbar();\n            });\n            return;\n        }\n        adaptiveTopbarFrame = window.setTimeout(() => {\n            adaptiveTopbarFrame = null;\n            syncAdaptiveTopbar();\n        }, 16);\n    }\n\n    function initializeAdaptiveTopbar() {\n        if (adaptiveTopbarBound)\n            return;\n        cacheAdaptiveTopbar();\n        if (!adaptiveTopbarHome || !adaptiveTopbar)\n            return;\n        adaptiveTopbarBound = true;\n        syncAdaptiveTopbar();\n        window.addEventListener(\'scroll\', scheduleAdaptiveTopbarSync, { passive: true });\n    }\n\n    function scheduleFirstLaunchHaptic() {\n        if (!isMarketplaceSurface())\n            return false;\n        if (launchHapticPlayed || launchHapticTimer !== null || launchState.revealed)\n            return false;\n        const { reducedMotion, launchSeen } = getLaunchFlags();\n        if (reducedMotion || launchSeen || document.visibilityState === \'hidden\')\n            return false;\n        if (typeof window.hapticImpact !== \'function\')\n            return false;\n        const delay = Math.max(0, FIRST_LAUNCH_HAPTIC_DELAY_MS - (Date.now() - startedAt));\n        launchHapticTimer = window.setTimeout(() => {\n            launchHapticTimer = null;\n            if (launchHapticPlayed || launchState.revealed)\n                return;\n            const flags = getLaunchFlags();\n            if (flags.reducedMotion || flags.launchSeen || document.visibilityState === \'hidden\')\n                return;\n            if (typeof window.hapticImpact !== \'function\')\n                return;\n            launchHapticPlayed = true;\n            window.hapticImpact(\'soft\');\n        }, delay);\n        return true;\n    }\n\n    if (launchState.revealed || root.classList.contains(\'nevo-runtime-ready\'))\n        root.classList.remove(\'nevo-runtime-booting\');\n    else\n        root.classList.add(\'nevo-runtime-booting\');\n    applyDzBootstrapBrand();\n    installBuyerThemeChromeSync();\n\n    if (document.readyState === \'loading\') {\n        document.addEventListener(\'DOMContentLoaded\', () => {\n            initializeAdaptiveTopbar();\n            scheduleFirstLaunchHaptic();\n        }, { once: true });\n    }\n    else {\n        initializeAdaptiveTopbar();\n        scheduleFirstLaunchHaptic();\n    }\n\n    function waitForDom() {\n        if (document.readyState !== \'loading\')\n            return Promise.resolve();\n        return new Promise(resolve => {\n            document.addEventListener(\'DOMContentLoaded\', resolve, { once: true });\n        });\n    }\n\n    function ensureSplash() {\n        let splash = document.getElementById(\'nevoBootSplash\');\n        if (splash) {\n            applyDzBootstrapBrand();\n            return splash;\n        }\n        if (launchState.revealed || root.classList.contains(\'nevo-runtime-ready\'))\n            return null;\n        splash = document.createElement(\'div\');\n        splash.id = \'nevoBootSplash\';\n        splash.setAttribute(\'role\', \'status\');\n        splash.setAttribute(\'aria-live\', \'polite\');\n        splash.setAttribute(\'aria-label\', \'DZ загружается\');\n        splash.innerHTML = `\n            <div class="nevo-splash-card">\n                <div class="nevo-splash-mark" aria-hidden="true">DZ</div>\n            </div>`;\n        document.body.prepend(splash);\n        return splash;\n    }\n\n    function setStatus(text) {\n        const status = document.getElementById(\'nevoBootStatus\');\n        if (status && text)\n            status.textContent = String(text);\n    }\n\n    function closeSplash(options = {}) {\n        if (launchState.closing || launchState.revealed)\n            return;\n        launchState.closing = true;\n        const policy = launchPolicy();\n        const requestedExitMs = options.exitMs === undefined ? policy.exitMs : Number(options.exitMs);\n        const elapsedMs = Math.max(0, Date.now() - startedAt);\n        const remainingMs = Math.max(0, HARD_BOOT_LIMIT_MS - elapsedMs);\n        const shortLaunch = policy.minVisibleMs === 0;\n        const maxExitMs = shortLaunch ? Math.min(remainingMs, policy.exitMs) : remainingMs;\n        const exitMs = Math.max(\n            0,\n            Math.min(maxExitMs, Number.isFinite(requestedExitMs) ? requestedExitMs : policy.exitMs)\n        );\n        const requestedMinVisibleMs = options.minVisibleMs === undefined\n            ? policy.minVisibleMs\n            : Number(options.minVisibleMs);\n        const maxMinVisibleMs = shortLaunch\n            ? policy.minVisibleMs\n            : Math.max(0, HARD_BOOT_LIMIT_MS - exitMs);\n        const minVisibleMs = Math.max(\n            0,\n            Math.min(\n                maxMinVisibleMs,\n                Number.isFinite(requestedMinVisibleMs) ? requestedMinVisibleMs : policy.minVisibleMs\n            )\n        );\n        const delay = Math.max(0, minVisibleMs - elapsedMs);\n        window.setTimeout(() => {\n            const splash = document.getElementById(\'nevoBootSplash\');\n            markLaunchSeen();\n            root.style.setProperty(\'--dz-launch-exit-ms\', `${exitMs}ms`);\n            root.classList.remove(\'nevo-runtime-booting\');\n            root.classList.add(\'nevo-runtime-ready\');\n            launchState.revealed = true;\n            if (launchHapticTimer !== null) {\n                window.clearTimeout(launchHapticTimer);\n                launchHapticTimer = null;\n            }\n            if (hardBootTimer !== null) {\n                window.clearTimeout(hardBootTimer);\n                hardBootTimer = null;\n            }\n            if (launchState.hardTimer !== null) {\n                window.clearTimeout(launchState.hardTimer);\n                launchState.hardTimer = null;\n            }\n            if (!splash)\n                return;\n            splash.style.setProperty(\'--dz-launch-exit-ms\', `${exitMs}ms`);\n            splash.classList.add(\'nevo-splash-hide\');\n            window.setTimeout(() => splash.remove(), exitMs);\n        }, delay);\n    }\n\n    function armHardBootTimer(options = {}) {\n        if (hardBootTimer !== null || launchState.closing || launchState.revealed)\n            return;\n        const requestedMs = Number(options.hardBootTimeoutMs);\n        const timeoutMs = Number.isFinite(requestedMs)\n            ? Math.max(0, Math.min(HARD_BOOT_LIMIT_MS, requestedMs))\n            : HARD_BOOT_LIMIT_MS;\n        const remainingMs = Math.max(0, timeoutMs - (Date.now() - startedAt));\n        hardBootTimer = window.setTimeout(() => {\n            console.error(\'[runtime] hard launch timeout; revealing application\');\n            launchState.closing = false;\n            closeSplash({ minVisibleMs: 0, exitMs: 0 });\n        }, remainingMs);\n    }\n\n    function applySuperadminTheme() {\n        var _a, _b, _c, _d, _e, _f;\n        const body = document.body;\n        if (!body || !body.classList.contains(\'superadmin-app\'))\n            return;\n        const tg = ((_a = window.NEVO_TELEGRAM) === null || _a === void 0 ? void 0 : _a.webApp)\n            || ((_b = window.Telegram) === null || _b === void 0 ? void 0 : _b.WebApp);\n        const scheme = String((tg === null || tg === void 0 ? void 0 : tg.colorScheme) || \'\').toLowerCase()\n            || (((_c = window.matchMedia) === null || _c === void 0 ? void 0 : _c.call(window, \'(prefers-color-scheme: dark)\').matches) ? \'dark\' : \'light\');\n        const isDark = scheme === \'dark\';\n        body.classList.toggle(\'superadmin-theme-dark\', isDark);\n        body.classList.toggle(\'superadmin-theme-light\', !isDark);\n        root.style.colorScheme = isDark ? \'dark\' : \'light\';\n        try {\n            (_d = tg === null || tg === void 0 ? void 0 : tg.setHeaderColor) === null || _d === void 0 ? void 0 : _d.call(tg, isDark ? \'#151925\' : \'#FFFFFF\');\n            (_e = tg === null || tg === void 0 ? void 0 : tg.setBackgroundColor) === null || _e === void 0 ? void 0 : _e.call(tg, isDark ? \'#10131C\' : \'#F5F6FA\');\n            (_f = tg === null || tg === void 0 ? void 0 : tg.setBottomBarColor) === null || _f === void 0 ? void 0 : _f.call(tg, isDark ? \'#191E2A\' : \'#FFFFFF\');\n        }\n        catch (_) { }\n    }\n\n    async function begin(options = {}) {\n        if (bootPromise)\n            return bootPromise;\n        armHardBootTimer(options);\n        bootPromise = (async () => {\n            var _a, _b, _c;\n            await waitForDom();\n            ensureSplash();\n            applyDzBootstrapBrand();\n            applySuperadminTheme();\n            syncBuyerThemeChrome();\n            scheduleFirstLaunchHaptic();\n            const telegram = window.NEVO_TELEGRAM;\n            (_a = telegram === null || telegram === void 0 ? void 0 : telegram.init) === null || _a === void 0 ? void 0 : _a.call(telegram, {\n                ready: true,\n                expand: true,\n                disableVerticalSwipes: true,\n                hideBackButton: Boolean(options.hideBackButton)\n            });\n            (_b = telegram === null || telegram === void 0 ? void 0 : telegram.stabilizeViewport) === null || _b === void 0 ? void 0 : _b.call(telegram);\n            setStatus(\'ПРОВЕРЯЕМ СЕССИЮ\');\n            const initData = await (((_c = telegram === null || telegram === void 0 ? void 0 : telegram.waitForSession) === null || _c === void 0 ? void 0 : _c.call(telegram, {\n                timeoutMs: Number(options.sessionTimeoutMs || 5000),\n                intervalMs: 60\n            })) || Promise.resolve(\'\'));\n            if (isMarketplaceSurface())\n                setStatus(\'ЗАГРУЖАЕМ ТОВАРЫ\');\n            else\n                setStatus(initData ? \'ЗАГРУЖАЕМ ДАННЫЕ\' : \'ОТКРЫВАЕМ ПРИЛОЖЕНИЕ\');\n            return { initData, hasSession: Boolean(initData) };\n        })();\n        return bootPromise;\n    }\n\n    async function finishAfter(task, options = {}) {\n        // Launch reveal is deliberately independent from data boot. The head\n        // fallback may already own the timer; this call is idempotent.\n        armHardBootTimer(options);\n        closeSplash(options);\n\n        const marketplaceBoot = !marketplaceLaunchWaitConsumed\n            && isMarketplaceSurface()\n            && window.NEVO_MARKETPLACE_BOOT\n            && typeof window.NEVO_MARKETPLACE_BOOT.then === \'function\'\n            ? window.NEVO_MARKETPLACE_BOOT\n            : null;\n        const waitingForInitialMarketplace = Boolean(marketplaceBoot);\n        if (waitingForInitialMarketplace)\n            marketplaceLaunchWaitConsumed = true;\n\n        const effectiveTask = marketplaceBoot || task;\n        const requestedWaitMs = Math.max(1000, Number(options.maxTaskWaitMs || 9000));\n        const maxTaskWaitMs = waitingForInitialMarketplace\n            ? Math.max(DZ_MARKETPLACE_BOOT_WAIT_MS, requestedWaitMs)\n            : requestedWaitMs;\n        try {\n            await begin(options);\n            if (effectiveTask) {\n                await Promise.race([\n                    Promise.resolve(effectiveTask).catch(() => undefined),\n                    sleep(maxTaskWaitMs)\n                ]);\n            }\n        }\n        finally {\n            // The visual launch is already bounded independently; data boot keeps\n            // its current marketplace wait and recovery behavior.\n        }\n    }\n\n    document.addEventListener(\'visibilitychange\', () => {\n        var _a, _b;\n        if (document.visibilityState === \'visible\') {\n            (_b = (_a = window.NEVO_TELEGRAM) === null || _a === void 0 ? void 0 : _a.stabilizeViewport) === null || _b === void 0 ? void 0 : _b.call(_a);\n            applyDzBootstrapBrand();\n            applySuperadminTheme();\n            syncBuyerThemeChrome();\n            syncAdaptiveTopbar();\n        }\n    });\n    window.addEventListener(\'focus\', () => {\n        var _a, _b;\n        (_b = (_a = window.NEVO_TELEGRAM) === null || _a === void 0 ? void 0 : _a.stabilizeViewport) === null || _b === void 0 ? void 0 : _b.call(_a);\n        applyDzBootstrapBrand();\n        applySuperadminTheme();\n        syncBuyerThemeChrome();\n        syncAdaptiveTopbar();\n    });\n\n    window.NEVO_RUNTIME = Object.freeze({\n        begin,\n        finishAfter,\n        closeSplash,\n        launchPolicy,\n        syncAdaptiveTopbar,\n        setStatus,\n        applySuperadminTheme,\n        syncBuyerThemeChrome\n    });\n})();\n'


def main() -> None:
    if already_applied():
        verify_result()
        print("UI18E Launch + Adaptive Topbar patch already applied")
        return

    verify_baseline()
    patch_index()
    write("webapp/js/runtime-stability.js", RUNTIME_JS)
    patch_runtime_css()
    patch_home_shell_css()
    patch_home_v2_css()
    patch_marketplace()
    patch_frontend_composition()
    patch_ui17_contract()
    (ROOT / "webapp/css/dz-launch-loading.css").unlink()
    verify_result()
    print("UI18E Launch + Adaptive Topbar patch applied")


if __name__ == "__main__":
    main()
