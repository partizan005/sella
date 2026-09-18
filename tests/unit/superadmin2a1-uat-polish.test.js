'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const html = fs.readFileSync(path.join(ROOT, 'webapp/superadmin.html'), 'utf8');
const css = fs.readFileSync(path.join(ROOT, 'webapp/css/superadmin-control-center-v2.css'), 'utf8');
const icons = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-icons.js'), 'utf8');

test('online count lives in the sticky Superadmin header, not in Overview', () => {
  assert.match(html, /class="superadmin-online-counter"/);
  assert.match(html, /id="statOnline">0</strong>/);
  assert.doesNotMatch(html, /class="superadmin-health-row"/);
});

test('online counter is neutral and compact rather than a green health card', () => {
  assert.match(css, /.superadmin-online-counter[sS]*?background:s*var(--sa-surface-soft)/);
  assert.match(css, /.superadmin-online-counter strong[sS]*?font-size:s*17px/);
  assert.match(css, /.superadmin-online-counter span[sS]*?font-size:s*8px/);
});

test('canonical action-refresh has obvious breaks and arrow corners', () => {
  assert.match(icons, /'action-refresh': '<path d="M20\.5 7\.5v5h-5"/><path d="M19\.1 12\.5a7\.8 7\.8 0 0 1-13\.6 4\.7"/><path d="M3\.5 16\.5v-5h5"/><path d="M4\.9 11\.5a7\.8 7\.8 0 0 1 13\.6-4\.7"/>'/);
  assert.match(icons, /version:s*'LAUNCH3C\.2'/);
  assert.match(html, /dz-icons\.js\?v=LAUNCH3C\.2/);
});

test('Superadmin renders the larger semantic refresh action', () => {
  assert.match(html, /class="superadmin-refresh-button"[sS]*?data-dz-icon="action-refresh"/);
  assert.match(css, /.superadmin-refresh-button svg[sS]*?width:s*23px;[sS]*?height:s*23px;/);
});

test('2A.1 shell cache-bust is explicit', () => {
  assert.match(html, /superadmin-control-center-v2\.css\?v=SUPERADMIN2A\.1/);
  assert.match(html, /data-build="SUPERADMIN2A\.1"/);
});
