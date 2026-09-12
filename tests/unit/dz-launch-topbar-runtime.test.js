const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const runtimePath = path.resolve(__dirname, '../../webapp/js/runtime-stability.js');
const runtimeSource = fs.readFileSync(runtimePath, 'utf8');
const indexPath = path.resolve(__dirname, '../../webapp/index.html');
const indexSource = fs.readFileSync(indexPath, 'utf8');
const fallbackSource = indexSource.match(/<script id="nevo-critical-runtime-fallback">([\s\S]*?)<\/script>/)[1];
const splashStyleSource = indexSource.match(/<style id="nevo-local-splash-style">([\s\S]*?)<\/style>/)[1];
const runtimeCssSource = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/css/runtime-stability.css'),
  'utf8'
);

function classList(initial = []) {
  const values = new Set(initial);
  return {
    add(...names) { names.forEach(name => values.add(name)); },
    remove(...names) { names.forEach(name => values.delete(name)); },
    contains(name) { return values.has(name); },
    toggle(name, force) {
      const enabled = force === undefined ? !values.has(name) : Boolean(force);
      if (enabled) values.add(name);
      else values.delete(name);
      return enabled;
    }
  };
}

function loadRuntime({
  seen = false,
  reduced = false,
  storageThrows = false,
  headRevealed = false,
  splashInitiallyPresent = true
} = {}) {
  let now = 0;
  let removed = false;
  let splashPresent = splashInitiallyPresent;
  let scrollY = 0;
  let createCount = 0;
  let prependCount = 0;
  let nextTimerId = 1;
  let nextFrameId = 1;
  const timers = new Map();
  const animationFrames = new Map();
  const windowListeners = new Map();
  const storageWrites = [];
  const rootStyle = new Map();
  const root = {
    classList: classList(headRevealed ? ['nevo-runtime-ready'] : []),
    style: {
      colorScheme: '',
      setProperty(name, value) { rootStyle.set(name, value); }
    }
  };
  const mark = { textContent: '', innerHTML: '' };
  const splash = {
    classList: classList(),
    style: { setProperty() {} },
    setAttribute() {},
    querySelector(selector) {
      return selector.includes('splash-mark') ? mark : null;
    },
    remove() { removed = true; splashPresent = false; }
  };
  const body = {
    classList: classList(),
    prepend() { prependCount += 1; splashPresent = true; }
  };
  const topbar = { classList: classList() };
  const home = {
    hidden: false,
    classList: classList(),
    getAttribute(name) {
      return name === 'aria-hidden' ? (this.hidden ? 'true' : 'false') : null;
    },
    querySelector(selector) {
      return selector === '.buyer-topbar' ? topbar : null;
    }
  };
  const document = {
    documentElement: root,
    body,
    title: 'DZ',
    readyState: 'complete',
    visibilityState: 'visible',
    addEventListener() {},
    getElementById(id) {
      if (id === 'nevoBootSplash' && splashPresent && !removed) return splash;
      if (id === 'homePage') return home;
      return null;
    },
    createElement() { createCount += 1; return splash; }
  };
  const sessionStorage = {
    getItem(key) {
      if (storageThrows) throw new Error('storage unavailable');
      return key === 'dz-launch-seen-v1' && seen ? '1' : null;
    },
    setItem(key, value) {
      if (storageThrows) throw new Error('storage unavailable');
      storageWrites.push([key, value]);
    }
  };
  const window = {
    document,
    sessionStorage,
    __DZ_LAUNCH_STATE__: headRevealed ? {
      startedAt: 0,
      closing: true,
      revealed: true,
      hardTimer: null
    } : undefined,
    get scrollY() { return scrollY; },
    matchMedia: () => ({ matches: reduced }),
    setTimeout(callback, delay) {
      const id = nextTimerId++;
      timers.set(id, { callback, delay });
      return id;
    },
    clearTimeout(id) { timers.delete(id); },
    requestAnimationFrame(callback) {
      const id = nextFrameId++;
      animationFrames.set(id, callback);
      return id;
    },
    cancelAnimationFrame(id) { animationFrames.delete(id); },
    addEventListener(type, callback, options) {
      const listeners = windowListeners.get(type) || [];
      listeners.push({ callback, options });
      windowListeners.set(type, listeners);
    }
  };
  const context = vm.createContext({
    window,
    document,
    sessionStorage,
    console,
    Date: { now: () => now },
    Promise
  });
  vm.runInContext(runtimeSource, context, { filename: runtimePath });

  return {
    runtime: window.NEVO_RUNTIME,
    root,
    splash,
    home,
    topbar,
    storageWrites,
    timers,
    animationFrames,
    windowListeners,
    rootStyle,
    getSplash() { return document.getElementById('nevoBootSplash'); },
    creationCounts() { return { createCount, prependCount }; },
    setNow(value) { now = value; },
    setScrollY(value) { scrollY = value; },
    dispatchWindowEvent(type) {
      for (const listener of windowListeners.get(type) || []) listener.callback();
    },
    runAnimationFrame() {
      const entry = animationFrames.entries().next().value;
      assert.ok(entry, 'expected a pending animation frame');
      const [id, callback] = entry;
      animationFrames.delete(id);
      callback(now);
    },
    runNextTimer() {
      const entry = timers.entries().next().value;
      assert.ok(entry, 'expected a pending timer');
      const [id, timer] = entry;
      timers.delete(id);
      now += timer.delay;
      timer.callback();
      return timer.delay;
    }
  };
}

function loadFallbackWithoutSplash({ seen = false, reduced = false, splashInitiallyPresent = false } = {}) {
  let now = 0;
  let splashPresent = splashInitiallyPresent;
  let nextTimerId = 1;
  const timers = new Map();
  const storageWrites = [];
  const rootStyle = new Map();
  const root = {
    classList: classList(),
    style: { setProperty(name, value) { rootStyle.set(name, value); } }
  };
  const splash = {
    classList: classList(),
    style: { setProperty() {} },
    parentNode: { removeChild() { splashPresent = false; } }
  };
  const document = {
    documentElement: root,
    getElementById(id) {
      return id === 'nevoBootSplash' && splashPresent ? splash : null;
    }
  };
  const window = {
    document,
    NEVO_CONFIG: {},
    getTelegramInitData: () => '',
    hasTelegramSession: () => false,
    escHtml: value => String(value),
    apiFetch: async () => {},
    sessionStorage: {
      getItem(key) {
        return key === 'dz-launch-seen-v1' && seen ? '1' : null;
      },
      setItem(key, value) { storageWrites.push([key, value]); }
    },
    matchMedia: () => ({ matches: reduced }),
    setTimeout(callback, delay) {
      const id = nextTimerId++;
      timers.set(id, { callback, delay });
      return id;
    },
    clearTimeout(id) { timers.delete(id); }
  };
  vm.runInContext(fallbackSource, vm.createContext({
    window,
    document,
    console: { error() {} },
    Date: { now: () => now },
    Promise
  }), { filename: indexPath });

  function splashIsBlocking() {
    if (!splashPresent) return false;
    const computed = { display: 'block', visibility: 'visible', 'pointer-events': 'auto' };
    for (const match of splashStyleSource.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
      const selectors = match[1].split(',').map(value => value.trim());
      const matchesSplash = selectors.some(selector => (
        selector === '#nevoBootSplash' ||
        (selector === 'html.nevo-runtime-ready #nevoBootSplash' && root.classList.contains('nevo-runtime-ready'))
      ));
      if (!matchesSplash) continue;
      for (const declaration of match[2].split(';')) {
        const separator = declaration.indexOf(':');
        if (separator < 0) continue;
        computed[declaration.slice(0, separator).trim()] = declaration.slice(separator + 1).trim();
      }
    }
    return computed.display !== 'none' && computed.visibility !== 'hidden' && computed['pointer-events'] !== 'none';
  }

  return {
    runtime: window.NEVO_RUNTIME,
    root,
    splash,
    timers,
    storageWrites,
    rootStyle,
    insertSplash() { splashPresent = true; },
    splashIsBlocking,
    runNextTimer() {
      const entry = [...timers.entries()].sort((left, right) => (
        left[1].delay - right[1].delay
      ))[0];
      assert.ok(entry, 'expected a pending fallback timer');
      const [id, timer] = entry;
      timers.delete(id);
      now += timer.delay;
      timer.callback();
      return timer.delay;
    },
    dropTimerWithDelay(delay) {
      const entry = [...timers.entries()].find(([, timer]) => timer.delay === delay);
      assert.ok(entry, `expected a ${delay}ms timer`);
      timers.delete(entry[0]);
    },
    runTimerWithDelay(delay) {
      const entry = [...timers.entries()].find(([, timer]) => timer.delay === delay);
      assert.ok(entry, `expected a ${delay}ms timer`);
      timers.delete(entry[0]);
      now += entry[1].delay;
      entry[1].callback();
      return entry[1].delay;
    }
  };
}

test('launch policy uses the full first-session timing and short repeat or reduced timing', () => {
  const first = loadRuntime();
  const repeat = loadRuntime({ seen: true });
  const reduced = loadRuntime({ reduced: true });

  assert.deepEqual(
    { ...first.runtime.launchPolicy() },
    { minVisibleMs: 660, exitMs: 300 }
  );
  assert.deepEqual(
    { ...repeat.runtime.launchPolicy() },
    { minVisibleMs: 0, exitMs: 160 }
  );
  assert.deepEqual(
    { ...reduced.runtime.launchPolicy() },
    { minVisibleMs: 0, exitMs: 160 }
  );
});

test('launch policy and splash closure tolerate unavailable session storage', () => {
  const fixture = loadRuntime({ storageThrows: true });

  assert.doesNotThrow(() => fixture.runtime.launchPolicy());
  assert.doesNotThrow(() => fixture.runtime.closeSplash({ minVisibleMs: 0 }));
  assert.doesNotThrow(() => fixture.runNextTimer());
});

test('closeSplash starts one exit, reveals the app first, and records the session at exit start', () => {
  const fixture = loadRuntime();

  fixture.runtime.closeSplash({ minVisibleMs: 0 });
  fixture.runtime.closeSplash({ minVisibleMs: 0 });

  assert.equal(fixture.timers.size, 1);
  assert.deepEqual(fixture.storageWrites, []);
  fixture.runNextTimer();
  assert.equal(fixture.root.classList.contains('nevo-runtime-booting'), false);
  assert.equal(fixture.root.classList.contains('nevo-runtime-ready'), true);
  assert.equal(fixture.splash.classList.contains('nevo-splash-hide'), true);
  assert.deepEqual(fixture.storageWrites, [['dz-launch-seen-v1', '1']]);
  assert.equal(fixture.timers.size, 1, 'only the removal timer remains');
});

test('repeat and reduced launches clamp oversized legacy timings to the short policy', () => {
  for (const fixture of [loadRuntime({ seen: true }), loadRuntime({ reduced: true })]) {
    fixture.runtime.closeSplash({ minVisibleMs: 700, exitMs: 300 });

    assert.deepEqual([...fixture.timers.values()].map(timer => timer.delay), [0]);
    fixture.runNextTimer();
    assert.deepEqual([...fixture.timers.values()].map(timer => timer.delay), [160]);
  }
});

test('oversized first-launch timings cannot keep the overlay past 1600ms', () => {
  const fixture = loadRuntime();

  fixture.runtime.closeSplash({ minVisibleMs: 9000, exitMs: 9000 });
  const revealDelay = fixture.runNextTimer();
  const removalDelay = fixture.runNextTimer();

  assert.ok(revealDelay + removalDelay <= 1600);
});

test('fallback root state automatically keeps a post-timeout splash non-blocking', () => {
  const fixture = loadFallbackWithoutSplash();

  assert.equal(fixture.runNextTimer(), 660);
  assert.equal(fixture.root.classList.contains('nevo-runtime-ready'), true);
  fixture.insertSplash();

  assert.equal(fixture.splash.classList.contains('nevo-splash-hide'), false);
  assert.equal(fixture.splashIsBlocking(), false);
});

test('head fallback schedules the complete first launch without waiting for bottom scripts', () => {
  const fixture = loadFallbackWithoutSplash({ splashInitiallyPresent: true });

  assert.deepEqual(
    [...fixture.timers.values()].map(timer => timer.delay).sort((a, b) => a - b),
    [660, 1600]
  );
  assert.equal(fixture.runNextTimer(), 660);
  assert.equal(fixture.root.classList.contains('nevo-runtime-ready'), true);
  assert.equal(fixture.runNextTimer(), 300);
  assert.deepEqual(fixture.storageWrites, [['dz-launch-seen-v1', '1']]);
});

test('head fallback schedules repeat and reduced launch completion immediately', () => {
  for (const fixture of [
    loadFallbackWithoutSplash({ seen: true, splashInitiallyPresent: true }),
    loadFallbackWithoutSplash({ reduced: true, splashInitiallyPresent: true })
  ]) {
    assert.equal(Math.min(...[...fixture.timers.values()].map(timer => timer.delay)), 0);
    assert.equal(fixture.runNextTimer(), 0);
    assert.equal(fixture.root.classList.contains('nevo-runtime-ready'), true);
    assert.equal(fixture.rootStyle.get('--dz-launch-exit-ms'), '160ms');
    assert.equal(fixture.runNextTimer(), 160);
  }
});

test('external runtime adopts a completed head launch without re-entering boot', () => {
  const fixture = loadRuntime({ seen: true, headRevealed: true });

  assert.equal(fixture.root.classList.contains('nevo-runtime-ready'), true);
  assert.equal(fixture.root.classList.contains('nevo-runtime-booting'), false);
  fixture.runtime.closeSplash();
  assert.equal(fixture.timers.size, 0);
});

test('external begin does not recreate a splash after a slow head reveal', async () => {
  const fixture = loadRuntime({
    seen: true,
    headRevealed: true,
    splashInitiallyPresent: false
  });

  await fixture.runtime.begin();
  await Promise.resolve();

  assert.deepEqual(fixture.creationCounts(), { createCount: 0, prependCount: 0 });
  assert.equal(fixture.getSplash(), null);
});

test('hard watchdog reveals a non-blocking app at the absolute 1600ms limit', () => {
  const fixture = loadFallbackWithoutSplash({ splashInitiallyPresent: true });

  fixture.dropTimerWithDelay(660);
  assert.equal(fixture.runTimerWithDelay(1600), 1600);
  assert.equal(fixture.runTimerWithDelay(0), 0);

  assert.equal(fixture.root.classList.contains('nevo-runtime-ready'), true);
  assert.equal(fixture.splashIsBlocking(), false);
});

test('boot visibility protection is scoped to Control Plane surfaces', () => {
  assert.match(
    runtimeCssSource,
    /html\.nevo-runtime-booting body\.admin-app > :not\(#nevoBootSplash\)/
  );
  assert.match(
    runtimeCssSource,
    /html\.nevo-runtime-booting body\.superadmin-app > :not\(#nevoBootSplash\)/
  );
  assert.doesNotMatch(
    runtimeCssSource,
    /html\.nevo-runtime-booting body(?:\.nevo-native-app)? > :not\(#nevoBootSplash\)/
  );
});

test('adaptive topbar uses 8/28px hysteresis and clears outside Home', () => {
  const fixture = loadRuntime();

  assert.equal(typeof fixture.runtime.syncAdaptiveTopbar, 'function');
  fixture.setScrollY(28);
  fixture.runtime.syncAdaptiveTopbar();
  assert.equal(fixture.topbar.classList.contains('is-compact'), true);

  fixture.setScrollY(9);
  fixture.runtime.syncAdaptiveTopbar();
  assert.equal(fixture.topbar.classList.contains('is-compact'), true);

  fixture.setScrollY(8);
  fixture.runtime.syncAdaptiveTopbar();
  assert.equal(fixture.topbar.classList.contains('is-compact'), false);

  fixture.setScrollY(28);
  fixture.runtime.syncAdaptiveTopbar();
  fixture.home.hidden = true;
  fixture.runtime.syncAdaptiveTopbar();
  assert.equal(fixture.topbar.classList.contains('is-compact'), false);
});

test('adaptive topbar coalesces burst scroll events into one passive rAF update', () => {
  const fixture = loadRuntime();
  const scrollListeners = fixture.windowListeners.get('scroll') || [];

  assert.equal(scrollListeners.length, 1);
  assert.equal(scrollListeners[0].options && scrollListeners[0].options.passive, true);

  fixture.setScrollY(28);
  fixture.dispatchWindowEvent('scroll');
  fixture.dispatchWindowEvent('scroll');
  fixture.dispatchWindowEvent('scroll');
  assert.equal(fixture.animationFrames.size, 1);

  fixture.runAnimationFrame();
  assert.equal(fixture.animationFrames.size, 0);
  assert.equal(fixture.topbar.classList.contains('is-compact'), true);
});
