(() => {
  'use strict';

  const root = document.querySelector('[data-scroll-video-lab]');
  const canvas = document.querySelector('[data-scroll-video-canvas]');
  const status = document.querySelector('[data-scroll-video-status]');

  if (!root || !canvas) return;

  const ctx = canvas.getContext('2d', { alpha: false });
  if (!ctx) {
    root.dataset.state = 'missing-media';
    if (status) status.textContent = 'Canvas is unavailable in this browser.';
    return;
  }

  const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
  const loaded = new Map();
  const requested = new Map();
  const failed = new Set();

  let manifest = null;
  let currentFrame = 0;
  let targetFrame = 0;
  let lastTime = performance.now();
  let rafId = 0;
  let cssWidth = 0;
  let cssHeight = 0;
  let stopped = false;

  function setState(state, message) {
    root.dataset.state = state;
    if (status && message) status.textContent = message;
  }

  function normalizeManifest(value) {
    const frameCount = Number(value && value.frameCount);
    const pattern = value && typeof value.pattern === 'string' ? value.pattern : 'frame_%04d.webp';

    if (!Number.isInteger(frameCount) || frameCount < 1) {
      throw new Error('Invalid frameCount');
    }
    if (!pattern.includes('%04d')) {
      throw new Error('Frame pattern must include %04d');
    }

    return { frameCount, pattern };
  }

  function frameUrl(index) {
    const ordinal = String(index + 1).padStart(4, '0');
    const filename = manifest.pattern.replace('%04d', ordinal);
    return new URL(`./frames/${filename}`, window.location.href).href;
  }

  function loadFrame(index) {
    if (!manifest || index < 0 || index >= manifest.frameCount) return Promise.resolve(null);
    if (loaded.has(index)) return Promise.resolve(loaded.get(index));
    if (requested.has(index)) return requested.get(index);

    const promise = new Promise((resolve) => {
      const image = new Image();
      image.decoding = 'async';
      image.onload = () => {
        loaded.set(index, image);
        resolve(image);
      };
      image.onerror = () => {
        failed.add(index);
        resolve(null);
      };
      image.src = frameUrl(index);
    });

    requested.set(index, promise);
    return promise;
  }

  function nearestLoaded(index) {
    if (!manifest || loaded.size === 0) return null;
    if (loaded.has(index)) return loaded.get(index);

    for (let distance = 1; distance < manifest.frameCount; distance += 1) {
      const before = index - distance;
      const after = index + distance;
      if (before >= 0 && loaded.has(before)) return loaded.get(before);
      if (after < manifest.frameCount && loaded.has(after)) return loaded.get(after);
    }
    return null;
  }

  function resizeCanvas() {
    const rect = canvas.getBoundingClientRect();
    cssWidth = Math.max(1, rect.width || window.innerWidth || 1);
    cssHeight = Math.max(1, rect.height || window.innerHeight || 1);
    const dpr = Math.min(Math.max(window.devicePixelRatio || 1, 1), 2);

    canvas.width = Math.max(1, Math.round(cssWidth * dpr));
    canvas.height = Math.max(1, Math.round(cssHeight * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    draw(currentFrame);
  }

  function drawCover(image, alpha) {
    if (!image || !image.naturalWidth || !image.naturalHeight) return;

    const scale = Math.max(cssWidth / image.naturalWidth, cssHeight / image.naturalHeight);
    const width = image.naturalWidth * scale;
    const height = image.naturalHeight * scale;
    const x = (cssWidth - width) / 2;
    const y = (cssHeight - height) / 2;

    ctx.globalAlpha = alpha;
    ctx.drawImage(image, x, y, width, height);
  }

  function draw(playhead) {
    if (!manifest || cssWidth <= 0 || cssHeight <= 0) return;

    const clamped = Math.max(0, Math.min(manifest.frameCount - 1, playhead));
    const lowerIndex = Math.floor(clamped);
    const upperIndex = Math.min(manifest.frameCount - 1, lowerIndex + 1);
    const fraction = clamped - lowerIndex;
    const lower = loaded.get(lowerIndex) || nearestLoaded(lowerIndex);
    const upper = loaded.get(upperIndex);

    ctx.globalAlpha = 1;
    ctx.fillStyle = '#fff';
    ctx.fillRect(0, 0, cssWidth, cssHeight);

    if (lower) drawCover(lower, 1);
    if (upper && upper !== lower && fraction > 0) drawCover(upper, fraction);

    ctx.globalAlpha = 1;
    root.dataset.currentFrame = String(Math.round(clamped));
  }

  function updateTarget() {
    if (!manifest) return;
    if (motionQuery.matches) {
      targetFrame = 0;
      return;
    }

    const range = document.documentElement.scrollHeight - window.innerHeight;
    const progress = range > 0
      ? Math.min(1, Math.max(0, window.scrollY / range))
      : 0;
    targetFrame = progress * (manifest.frameCount - 1);
  }

  function tick(now) {
    if (stopped || !manifest) return;

    const dt = Math.min(Math.max((now - lastTime) / 1000, 0), 0.1);
    lastTime = now;

    if (motionQuery.matches) {
      currentFrame = 0;
    } else {
      const alpha = 1 - Math.exp(-dt * 9);
      currentFrame += (targetFrame - currentFrame) * alpha;
      if (Math.abs(targetFrame - currentFrame) < 0.001) currentFrame = targetFrame;
    }

    draw(currentFrame);
    rafId = window.requestAnimationFrame(tick);
  }

  function queueProgressiveFrames() {
    const priority = [];
    for (let index = 0; index < manifest.frameCount; index += 8) priority.push(index);
    priority.push(manifest.frameCount - 1);

    const queue = [];
    const queued = new Set();
    for (const index of priority) {
      if (!queued.has(index)) {
        queued.add(index);
        queue.push(index);
      }
    }
    for (let index = 0; index < manifest.frameCount; index += 1) {
      if (!queued.has(index)) queue.push(index);
    }

    let cursor = 0;
    const pump = () => {
      if (stopped) return;
      let batch = 0;
      while (cursor < queue.length && batch < 4) {
        loadFrame(queue[cursor]);
        cursor += 1;
        batch += 1;
      }
      if (cursor < queue.length) window.setTimeout(pump, 0);
    };
    pump();
  }

  function applyMotionPreference() {
    root.dataset.reducedMotion = String(motionQuery.matches);
    if (motionQuery.matches) {
      currentFrame = 0;
      targetFrame = 0;
      draw(0);
    } else {
      updateTarget();
    }
  }

  function cleanup() {
    stopped = true;
    window.cancelAnimationFrame(rafId);
    window.removeEventListener('scroll', updateTarget);
    window.removeEventListener('resize', resizeCanvas);
    if (typeof motionQuery.removeEventListener === 'function') {
      motionQuery.removeEventListener('change', applyMotionPreference);
    } else if (typeof motionQuery.removeListener === 'function') {
      motionQuery.removeListener(applyMotionPreference);
    }
  }

  async function boot() {
    try {
      const response = await fetch(new URL('./frames/manifest.json', window.location.href), { cache: 'no-store' });
      if (!response.ok) throw new Error(`Manifest HTTP ${response.status}`);

      manifest = normalizeManifest(await response.json());
      const first = await loadFrame(0);
      if (!first) throw new Error('First frame failed to load');

      resizeCanvas();
      currentFrame = 0;
      targetFrame = 0;
      draw(0);
      root.dataset.reducedMotion = String(motionQuery.matches);
      setState('ready');

      window.addEventListener('scroll', updateTarget, { passive: true });
      window.addEventListener('resize', resizeCanvas, { passive: true });
      if (typeof motionQuery.addEventListener === 'function') {
        motionQuery.addEventListener('change', applyMotionPreference);
      } else if (typeof motionQuery.addListener === 'function') {
        motionQuery.addListener(applyMotionPreference);
      }
      window.addEventListener('pagehide', cleanup, { once: true });

      applyMotionPreference();
      queueProgressiveFrames();
      lastTime = performance.now();
      rafId = window.requestAnimationFrame(tick);
    } catch (error) {
      manifest = null;
      currentFrame = 0;
      targetFrame = 0;
      root.dataset.currentFrame = '0';
      root.dataset.reducedMotion = String(motionQuery.matches);
      setState('missing-media', 'Scroll-video media has not been generated yet. Add a DZ source video and build the frame sequence to activate this lab.');
    }
  }

  boot();
})();
