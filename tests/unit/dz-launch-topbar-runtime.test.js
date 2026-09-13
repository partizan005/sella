const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const runtimePath = path.resolve(__dirname, '../../webapp/js/runtime-stability.js');
const runtimeSource = fs.readFileSync(runtimePath, 'utf8');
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
  const splashListeners = new Map();
  const storageWrites = [];
  const rootStyle = new Map();
  const splashStyle = new Map();
  const root = {
    classList: classList(headRevealed ? ['nevo-runtime-ready'] : []),
    style: {
      colorScheme: '',
      setProperty(name, value) { rootStyle.set(name, value); }
    },
    getAttribute() { return 'light'; }
  };
  const mark = { textContent: '', innerHTML: '' };
  const splash = {
    classList: classList(),
    offsetWidth: 320,
    style: { setProperty(name, value) { splashStyle.set(name, value); } },
    setAttribute() {},
    addEventListener(type, callback) {
      const listeners = splashListeners.get(type) || [];
      listeners.push(callback);
      splashListeners.set(type, listeners);
    },
    removeEventListener(type, callback) {
      const listeners = splashListeners.get(type) || [];
      splashListeners.set(type, listeners.filter(listener => listener !== callback));
    },
    querySelector(selector) {
      return selector.includes('splash-mark') ? mark : null;
    },
    querySelectorAll() { return []; },
    remove() { removed = true; splashPresent = false; }
  };
  const body = {
    classList: classList(['nevo-native-app']),
    prepend() { prependCount += 1; splashPresent = true; }
  };
  const topbar = { classList: classList() };
  const home = {
    hidden: false,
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
      return key === 'dz-launch-seen-v6' && seen ? '1' : null;
    },
    setItem(key, value) {
      if (storageThrows) throw new Error('storage unavailable');
      storageWrites.push([key, value]);
    }
  };
  const window = {
    document,
    location: { pathname: '/index.html' },
    performance: { timeOrigin: 0 },
    sessionStorage,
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
    addEventListener(type, callback, options) {
      const listeners = windowListeners.get(type) || [];
      listeners.push({ callback, options });
      windowListeners.set(type, listeners);
    }
  };
  window.__DZ_LAUNCH_STATE__ = headRevealed ? {
    startedAt: 0,
    visibleAt: 0,
    closing: true,
    revealed: true,
    hardTimer: null
  } : undefined;

  const context = vm.createContext({
    window,
    document,
    sessionStorage,
    console,
    Date: { now: () => now },
    Promise,
    Number,
    String,
    Boolean,
    Object,
    Array,
    Math,
    Set,
    Map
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
    splashStyle,
    getSplash() { return document.getElementById('nevoBootSplash'); },
    creationCounts() { return { createCount, prependCount }; },
    setScrollY(value) { scrollY = value; },
    dispatchSplashTransitionEnd(propertyName = 'opacity') {
      for (const listener of [...(splashListeners.get('transitionend') || [])]) {
        listener({ propertyName });
      }
    },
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
      const entry = [...timers.entries()].sort((left, right) => left[1].delay - right[1].delay)[0];
      assert.ok(entry, 'expected a pending timer');
      const [id, timer] = entry;
      timers.delete(id);
      now += timer.delay;
      timer.callback();
      return timer.delay;
    }
  };
}

test('launch policy uses full first-session timing and short repeat/reduced timing', () => {
  assert.deepEqual({ ...loadRuntime().runtime.launchPolicy() }, { minVisibleMs: 1100, exitMs: 300 });
  assert.deepEqual({ ...loadRuntime({ seen: true }).runtime.launchPolicy() }, { minVisibleMs: 0, exitMs: 160 });
  assert.deepEqual({ ...loadRuntime({ reduced: true }).runtime.launchPolicy() }, { minVisibleMs: 0, exitMs: 160 });
});

test('launch policy and splash closure tolerate unavailable session storage', () => {
  const fixture = loadRuntime({ storageThrows: true });
  assert.doesNotThrow(() => fixture.runtime.launchPolicy());
  assert.doesNotThrow(() => fixture.runtime.closeSplash({ minVisibleMs: 0 }));
  assert.doesNotThrow(() => fixture.runNextTimer());
});

test('closeSplash starts one explicit fade and records the session when Home becomes visible', () => {
  const fixture = loadRuntime();
  fixture.runtime.closeSplash({ minVisibleMs: 0 });
  fixture.runtime.closeSplash({ minVisibleMs: 0 });
  assert.equal(fixture.timers.size, 1);
  assert.deepEqual(fixture.storageWrites, []);
  assert.equal(fixture.root.classList.contains('dz-launch-runtime-owned'), true);
  assert.equal(fixture.splashStyle.get('animation'), 'none');
  fixture.runNextTimer();
  assert.equal(fixture.root.classList.contains('nevo-runtime-booting'), false);
  assert.equal(fixture.root.classList.contains('nevo-runtime-ready'), true);
  assert.equal(fixture.splash.classList.contains('nevo-splash-hide'), false);
  assert.equal(fixture.splashStyle.get('visibility'), 'visible');
  assert.equal(fixture.splashStyle.get('opacity'), '0');
  assert.equal(fixture.splashStyle.get('transition'), 'opacity 300ms linear');
  assert.deepEqual(fixture.storageWrites, [['dz-launch-seen-v6', '1']]);
  assert.deepEqual([...fixture.timers.values()].map(timer => timer.delay), [420], 'only the bounded fallback removal timer remains');
  assert.notEqual(fixture.getSplash(), null);
  fixture.dispatchSplashTransitionEnd('opacity');
  assert.equal(fixture.getSplash(), null, 'normal removal follows opacity transitionend');
});

test('repeat and reduced launches clamp oversized legacy timings to the short policy', () => {
  for (const fixture of [loadRuntime({ seen: true }), loadRuntime({ reduced: true })]) {
    fixture.runtime.closeSplash({ minVisibleMs: 700, exitMs: 300 });
    assert.deepEqual([...fixture.timers.values()].map(timer => timer.delay), [0]);
    fixture.runNextTimer();
    assert.equal(fixture.splashStyle.get('transition'), 'opacity 160ms linear');
    assert.deepEqual([...fixture.timers.values()].map(timer => timer.delay), [280]);
    fixture.dispatchSplashTransitionEnd('opacity');
    assert.equal(fixture.getSplash(), null);
  }
});

test('first launch enforces its 1100ms floor and reserves a full 300ms visual exit inside a 2900ms envelope', () => {
  const floor = loadRuntime();
  floor.runtime.closeSplash({ minVisibleMs: 520 });
  assert.equal(floor.runNextTimer(), 1100);
  assert.equal(floor.splashStyle.get('transition'), 'opacity 300ms linear');
  assert.deepEqual([...floor.timers.values()].map(timer => timer.delay), [420]);

  const bounded = loadRuntime();
  bounded.runtime.closeSplash({ minVisibleMs: 9000, exitMs: 9000 });
  const revealDelay = bounded.runNextTimer();
  assert.ok(revealDelay <= 2600);
  assert.equal(bounded.splashStyle.get('transition'), 'opacity 300ms linear');
  assert.ok(revealDelay + 300 <= 2900);
});

test('external runtime adopts a completed launch without re-entering boot or recreating splash', async () => {
  const fixture = loadRuntime({ seen: true, headRevealed: true, splashInitiallyPresent: false });
  assert.equal(fixture.root.classList.contains('nevo-runtime-ready'), true);
  assert.equal(fixture.root.classList.contains('nevo-runtime-booting'), false);
  await fixture.runtime.begin();
  assert.deepEqual(fixture.creationCounts(), { createCount: 0, prependCount: 0 });
  assert.equal(fixture.getSplash(), null);
});

test('buyer launch CSS keeps Home painted, forces DZ blue, and has a 1600ms no-runtime fail-open', () => {
  assert.match(runtimeCssSource, /body\.admin-app > :not\(#nevoBootSplash\)/);
  assert.match(runtimeCssSource, /body\.superadmin-app > :not\(#nevoBootSplash\)/);
  assert.doesNotMatch(runtimeCssSource, /html\.nevo-runtime-booting body\.nevo-native-app > :not\(#nevoBootSplash\)/);
  assert.match(runtimeCssSource, /body\.nevo-native-app #nevoBootSplash[\s\S]*#2AABEE/i);
  assert.match(runtimeCssSource, /dzLaunchCssFailOpen[\s\S]*1600ms|1600ms[\s\S]*dzLaunchCssFailOpen/);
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

test('adaptive topbar owns one passive scroll listener and coalesces work into one rAF', () => {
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

test('adaptive topbar CSS fixes 52px geometry, semantic compact surface, and reduced-motion transitions', () => {
  assert.match(runtimeCssSource, /buyer-topbar[\s\S]*height:\s*52px/);
  assert.match(runtimeCssSource, /buyer-topbar\.is-compact[\s\S]*background:/);
  assert.match(runtimeCssSource, /buyer-icon-btn[\s\S]*width:\s*44px[\s\S]*height:\s*44px/);
  assert.match(runtimeCssSource, /prefers-reduced-motion[\s\S]*buyer-topbar[\s\S]*transition-duration:\s*0s/);
});
