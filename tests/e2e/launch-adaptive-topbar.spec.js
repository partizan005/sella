const { test, expect } = require('@playwright/test');
const { prepareDzPage } = require('./telegram-fixture');

const SPLASH = '#nevoBootSplash';
const SESSION_KEY = 'dz-launch-seen-v6';
const TEST_SESSION_GUARD = 'dz-launch-e2e-session-seeded-v6';

async function prepareLaunch(page, {
  colorScheme = 'light',
  reducedMotion = 'no-preference',
  seen = false,
  blockRuntime = false,
} = {}) {
  await page.emulateMedia({ reducedMotion });
  await page.addInitScript(({ sessionKey, launchSeen, testGuard }) => {
    const lifecycle = {
      startedAt: performance.now(),
      splashAttachedAt: null,
      markStyleAtAttach: null,
      rootReadyAt: null,
      homeReadyAt: null,
      exitDuration: null,
      splashHiddenAt: null,
      splashRemovedAt: null,
    };
    window.__DZ_LAUNCH_TEST_LIFECYCLE__ = lifecycle;
    const sampleLifecycle = () => {
      const sampledAt = performance.now();
      const splash = document.getElementById('nevoBootSplash');
      const home = document.getElementById('dzHomeV2');
      if (splash && lifecycle.splashAttachedAt === null) lifecycle.splashAttachedAt = sampledAt;
      if (splash && lifecycle.markStyleAtAttach === null) {
        const mark = splash.querySelector('.nevo-splash-mark');
        if (mark) {
          const style = getComputedStyle(mark);
          lifecycle.markStyleAtAttach = {
            animationName: style.animationName,
            transform: style.transform,
            opacity: style.opacity,
          };
        }
      }
      if (
        lifecycle.homeReadyAt === null
        && document.documentElement?.dataset?.dzHomeV2
        && home
        && !home.hidden
        && home.querySelector('.dz-home-audience')
        && home.querySelector('.dz-home-hero')
        && home.querySelector('.dz-home-trust')
      ) lifecycle.homeReadyAt = sampledAt;
      if (
        lifecycle.rootReadyAt === null
        && document.documentElement?.classList.contains('nevo-runtime-ready')
      ) {
        lifecycle.rootReadyAt = sampledAt;
        lifecycle.exitDuration = getComputedStyle(document.documentElement)
          .getPropertyValue('--dz-launch-exit-ms')
          .trim();
      }
      if (
        splash
        && lifecycle.splashHiddenAt === null
        && splash.classList.contains('nevo-splash-hide')
      ) lifecycle.splashHiddenAt = sampledAt;
      if (
        lifecycle.splashAttachedAt !== null
        && !splash
        && lifecycle.splashRemovedAt === null
      ) lifecycle.splashRemovedAt = sampledAt;
    };
    new MutationObserver(sampleLifecycle).observe(document, {
      attributes: true,
      attributeFilter: ['class', 'data-dz-home-v2', 'hidden'],
      childList: true,
      subtree: true,
    });
    queueMicrotask(sampleLifecycle);
    if (!sessionStorage.getItem(testGuard)) {
      if (launchSeen) sessionStorage.setItem(sessionKey, '1');
      else sessionStorage.removeItem(sessionKey);
      sessionStorage.setItem(testGuard, '1');
    }
  }, {
    sessionKey: SESSION_KEY,
    launchSeen: seen,
    testGuard: TEST_SESSION_GUARD,
  });
  await prepareDzPage(page, { colorScheme });

  if (blockRuntime) {
    await page.route('**/js/runtime-stability.js?*', async (route) => {
      await route.abort('failed');
    });
  }
}

async function waitForLifecycle(page, field) {
  await page.waitForFunction((name) => (
    window.__DZ_LAUNCH_TEST_LIFECYCLE__?.[name] !== null
  ), field);
  return page.evaluate(() => ({ ...window.__DZ_LAUNCH_TEST_LIFECYCLE__ }));
}

function elapsed(metrics, field) {
  return metrics[field] - metrics.startedAt;
}

for (const colorScheme of ['light', 'dark']) {
  test(`launch surface stays DZ blue in ${colorScheme} theme`, async ({ page }) => {
    await prepareLaunch(page, { colorScheme });
    await page.goto('/index.html', { waitUntil: 'commit' });

    const splash = page.locator(SPLASH);
    await expect(splash).toBeAttached();
    await expect(splash).toHaveCSS('background-color', 'rgb(42, 171, 238)');
    await expect(splash).toHaveCSS('background-image', 'none');

    const mark = splash.locator('.nevo-splash-mark');
    await expect(mark).toHaveText('DZ');
    await expect(mark).toHaveCSS('color', 'rgb(255, 255, 255)');
    await expect(mark).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
    await expect(mark).toHaveCSS('background-image', 'none');
    await expect(mark).toHaveCSS('box-shadow', 'none');
    await expect(splash.locator(
      '.nevo-splash-name, .nevo-splash-sub, .nevo-splash-loader, #nevoBootStatus',
    )).toHaveCount(0);

    await expect(page.locator('#app')).toHaveCSS('visibility', 'visible');
  });
}

test('first-session launch reveals only into painted Home and fades smoothly', async ({ page }) => {
  await prepareLaunch(page);
  await page.goto('/index.html', { waitUntil: 'commit' });

  const splash = page.locator(SPLASH);
  await expect(splash).toBeAttached();
  const metrics = await waitForLifecycle(page, 'splashRemovedAt');
  expect(metrics.homeReadyAt).not.toBeNull();
  expect(metrics.rootReadyAt).not.toBeNull();
  expect(metrics.homeReadyAt).toBeLessThanOrEqual(metrics.rootReadyAt);
  expect(elapsed(metrics, 'rootReadyAt')).toBeGreaterThanOrEqual(1_000);
  expect(elapsed(metrics, 'rootReadyAt')).toBeLessThanOrEqual(2_650);
  expect(metrics.exitDuration).toBe('300ms');
  expect(elapsed(metrics, 'splashRemovedAt')).toBeGreaterThanOrEqual(1_250);
  expect(elapsed(metrics, 'splashRemovedAt')).toBeLessThanOrEqual(2_950);
  expect(metrics.splashRemovedAt - metrics.rootReadyAt).toBeGreaterThanOrEqual(250);
  expect(metrics.splashRemovedAt - metrics.rootReadyAt).toBeLessThanOrEqual(450);

  await expect(splash).toHaveCount(0);
  await expect(page.locator('#homePage')).toBeVisible();
  await expect(page.locator('#dzHomeV2 .dz-home-hero')).toBeVisible();
  await expect(page.locator('html')).toHaveClass(/nevo-runtime-ready/);
});

test('same-session reload uses the short launch exit', async ({ page }) => {
  await prepareLaunch(page);
  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await expect(page.locator(SPLASH)).toHaveCount(0, { timeout: 3_200 });
  await expect.poll(async () => page.evaluate((key) => (
    sessionStorage.getItem(key)
  ), SESSION_KEY)).toBe('1');

  await page.reload({ waitUntil: 'domcontentloaded' });

  const metrics = await waitForLifecycle(page, 'rootReadyAt');
  expect(elapsed(metrics, 'rootReadyAt')).toBeLessThanOrEqual(220);
  expect(metrics.exitDuration).toBe('160ms');
  await expect(page.locator(SPLASH)).toHaveCount(0, { timeout: 1_200 });
  await expect.poll(async () => page.evaluate(() => (
    window.NEVO_RUNTIME.launchPolicy().exitMs
  ))).toBe(160);
});

test('internal navigation never recreates the launch overlay', async ({ page }) => {
  await prepareLaunch(page, { seen: true });
  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await expect(page.locator(SPLASH)).toHaveCount(0, { timeout: 1_200 });

  await page.evaluate(() => window.openProfile());
  await expect(page.locator('#profilePage')).toBeVisible();
  await expect(page.locator(SPLASH)).toHaveCount(0);

  await page.evaluate(() => window.openHomePage());
  await expect(page.locator('#homePage')).toBeVisible();
  await expect(page.locator(SPLASH)).toHaveCount(0);
});

test('reduced motion keeps the mark static and exits quickly', async ({ page }) => {
  await prepareLaunch(page, { reducedMotion: 'reduce' });
  await page.goto('/index.html', { waitUntil: 'commit' });

  const initialMetrics = await waitForLifecycle(page, 'markStyleAtAttach');
  expect(initialMetrics.markStyleAtAttach).toEqual({
    animationName: 'none',
    transform: 'none',
    opacity: '1',
  });
  const metrics = await waitForLifecycle(page, 'rootReadyAt');
  expect(elapsed(metrics, 'rootReadyAt')).toBeLessThanOrEqual(220);
  expect(metrics.exitDuration).toBe('160ms');
  await expect(page.locator(SPLASH)).toHaveCount(0, { timeout: 1_200 });
});

test('critical fallback reveals Home when the external runtime fails', async ({ page }) => {
  await prepareLaunch(page, { blockRuntime: true });
  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });

  await expect(page.locator('#homePage')).toBeAttached();
  const metrics = await waitForLifecycle(page, 'rootReadyAt');
  expect(elapsed(metrics, 'rootReadyAt')).toBeLessThanOrEqual(1_600);
  await expect(page.locator(SPLASH)).toHaveCount(0, { timeout: 1_800 });
  await expect(page.locator('#homePage')).toBeVisible();
  await expect(page.locator('html')).toHaveClass(/nevo-runtime-ready/);
});

async function openTopbarTestPage(page, options = {}) {
  await prepareLaunch(page, { ...options, seen: true });
  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await expect(page.locator(SPLASH)).toHaveCount(0, { timeout: 1_200 });
  await expect(page.locator('#homePage')).toBeVisible();
}

async function scrollTopbarTo(page, scrollY) {
  await page.evaluate(async (nextScrollY) => {
    window.scrollTo(0, nextScrollY);
    await new Promise(resolve => window.requestAnimationFrame(() => (
      window.requestAnimationFrame(resolve)
    )));
  }, scrollY);
  await expect.poll(() => page.evaluate(() => Math.round(window.scrollY))).toBe(scrollY);
}

test('adaptive topbar keeps 52px geometry and applies 8/28px hysteresis', async ({ page }) => {
  await openTopbarTestPage(page);
  const topbar = page.locator('.buyer-topbar');
  const caption = topbar.locator('.buyer-brand-caption');
  const action = topbar.locator('.notification-trigger');

  await expect(topbar).not.toHaveClass(/is-compact/);
  await expect(topbar).toHaveCSS('position', 'sticky');
  await expect(topbar).toHaveCSS('height', '52px');
  await expect(action).toBeVisible();
  await expect(action).toBeEnabled();
  const actionBox = await action.boundingBox();
  expect(actionBox).not.toBeNull();
  expect(actionBox.width).toBeGreaterThanOrEqual(44);
  expect(actionBox.height).toBeGreaterThanOrEqual(44);
  await scrollTopbarTo(page, 28);
  await expect(topbar).toHaveClass(/is-compact/);
  await expect(topbar).toHaveCSS('height', '52px');
  await expect(caption).toHaveCSS('opacity', '0');
  const compactTop = await topbar.evaluate(element => element.getBoundingClientRect().top);

  await scrollTopbarTo(page, 96);
  const scrolledTop = await topbar.evaluate(element => element.getBoundingClientRect().top);
  expect(Math.abs(scrolledTop - compactTop)).toBeLessThanOrEqual(1);
  await expect(topbar).toHaveCSS('height', '52px');

  await scrollTopbarTo(page, 9);
  await expect(topbar).toHaveClass(/is-compact/);

  await scrollTopbarTo(page, 8);
  await expect(topbar).not.toHaveClass(/is-compact/);
  await expect(topbar).toHaveCSS('height', '52px');

  await action.click();
  await expect(page.locator('#notificationOverlay')).toHaveAttribute('aria-hidden', 'false');
});

for (const colorScheme of ['light', 'dark']) {
  test(`compact topbar uses a semantic ${colorScheme} surface without blur`, async ({ page }) => {
    await openTopbarTestPage(page, { colorScheme });
    const topbar = page.locator('.buyer-topbar');

    await expect(page.locator('html')).toHaveAttribute('data-nevo-theme', colorScheme);
    await expect(topbar).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
    await scrollTopbarTo(page, 28);
    await expect(topbar).toHaveClass(/is-compact/);

    const surface = await topbar.evaluate(element => {
      const style = getComputedStyle(element);
      return {
        background: style.backgroundColor,
        border: style.borderBottomColor,
        blur: style.backdropFilter || style.webkitBackdropFilter || 'none',
      };
    });
    expect(surface.background).not.toBe('rgba(0, 0, 0, 0)');
    expect(surface.border).not.toBe('rgba(0, 0, 0, 0)');
    expect(surface.blur).toBe('none');
  });
}

test('reduced motion disables adaptive topbar transitions', async ({ page }) => {
  await openTopbarTestPage(page, { reducedMotion: 'reduce' });
  const topbar = page.locator('.buyer-topbar');
  const caption = topbar.locator('.buyer-brand-caption');

  await expect(topbar).toHaveCSS('transition-duration', '0s');
  await expect(caption).toHaveCSS('transition-duration', '0s');
  await scrollTopbarTo(page, 28);
  await expect(topbar).toHaveClass(/is-compact/);
  await expect(caption).toHaveCSS('opacity', '0');
});

test('adaptive topbar clears compact state when Home becomes hidden', async ({ page }) => {
  await openTopbarTestPage(page);
  const topbar = page.locator('.buyer-topbar');

  await scrollTopbarTo(page, 28);
  await expect(topbar).toHaveClass(/is-compact/);

  await page.evaluate(() => window.openProfile());
  await expect(page.locator('#homePage')).toBeHidden();
  await expect(topbar).not.toHaveClass(/is-compact/);
});
