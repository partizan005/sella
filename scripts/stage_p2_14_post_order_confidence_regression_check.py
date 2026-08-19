from pathlib import Path
import os
import subprocess
import textwrap

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


runtime_path = "webapp/js/dz-post-order-confidence.js"
composition_path = "webapp/js/frontend-composition.js"
workflow_path = ".github/workflows/stage-p2-14-post-order-confidence-communication.yml"
report_path = "STAGE_P2_14_POST_ORDER_CONFIDENCE_COMMUNICATION_REPORT.md"
script_path = "scripts/stage_p2_14_post_order_confidence_regression_check.py"

runtime = read(runtime_path)
composition = read(composition_path)

base_ref = str(os.getenv("GITHUB_BASE_REF") or "").strip()
if base_ref:
    changed = {
        line.strip()
        for line in subprocess.check_output(
            ["git", "diff", "--name-only", f"origin/{base_ref}...HEAD"],
            cwd=ROOT,
            text=True,
        ).splitlines()
        if line.strip()
    }
    expected = {
        runtime_path,
        composition_path,
        workflow_path,
        report_path,
        script_path,
    }
    require(changed == expected, f"unexpected P2.14 scope: {sorted(changed)}")
    require(not any(path.endswith(".sql") for path in changed), "P2.14 must not change SQL")
    require(not any(path.startswith("bot/") for path in changed), "P2.14 must not change backend/bot code")

for marker in (
    "const BUILD = 'P2.14.0';",
    "const EVENT_SEPARATOR = '::status::';",
    "function eventKey(order)",
    "function migrateLegacySeenKeys()",
    "function updateEventBadge()",
    "function markEventNotificationsSeen()",
    "window.updateNotificationBadge = updateEventBadge;",
    "window.markCurrentNotificationsSeen = markEventNotificationsSeen;",
    "window.loadOrdersFromSupabase",
    "window.renderNotifications",
    "window.openOrders",
    "event.stopImmediatePropagation();",
    "window.DZ_POST_ORDER_CONFIDENCE = Object.freeze",
):
    require(marker in runtime, f"P2.14 runtime invariant missing: {marker}")

for forbidden in (
    "window.supabase",
    "createClient(",
    ".rpc(",
    "SUPABASE_SECRET_KEY",
    "SUPABASE_SERVICE_ROLE_KEY",
    "sb_secret_",
    "new MutationObserver(",
    "setInterval(",
    "apiFetch(",
    "apiJson(",
):
    require(forbidden not in runtime, f"P2.14 authority/polling regression: {forbidden}")

for marker in (
    "const DZ_POST_ORDER_CONFIDENCE_BUILD = 'P2.14.0';",
    "function loadDzPostOrderConfidence()",
    "./js/dz-post-order-confidence.js?v=",
    "loadDzPostOrderConfidence();",
    "document.documentElement.dataset.dzPostOrderConfidence = DZ_POST_ORDER_CONFIDENCE_BUILD;",
):
    require(marker in composition, f"P2.14 composition invariant missing: {marker}")

# Runtime behavior proof with a tiny browser mock:
# - legacy order-id seen state migrates without false unread;
# - a later status for the same order becomes unread;
# - marking seen clears the status event;
# - opening notifications refreshes through the existing /my-orders owner;
# - notification-card click is redirected to Orders, not the generic profile.
node_test = textwrap.dedent(
    r"""
    const fs = require('fs');
    const vm = require('vm');

    const store = new Map();
    global.localStorage = {
      getItem: (key) => store.has(key) ? store.get(key) : null,
      setItem: (key, value) => store.set(key, String(value))
    };
    const badge = { textContent: '', hidden: true };
    const overlay = {
      attrs: { 'aria-hidden': 'true' },
      classList: {
        values: new Set(),
        contains(value) { return this.values.has(value); },
        add(value) { this.values.add(value); }
      },
      getAttribute(name) { return this.attrs[name] || null; },
      setAttribute(name, value) { this.attrs[name] = String(value); }
    };
    global.document = {
      readyState: 'complete',
      documentElement: { dataset: {} },
      getElementById(id) {
        if (id === 'notificationBadge') return badge;
        if (id === 'notificationOverlay') return overlay;
        return null;
      }
    };
    global.window = global;
    window.location = { pathname: '/index.html' };
    window.setTimeout = setTimeout;
    window.NEVO_STORAGE = {
      KEYS: { seenNotifications: 'seen' },
      normalizeOrderHistoryStatus(value) {
        const raw = String(value || '').toLowerCase();
        if (raw.includes('отправ') || raw === 'shipped') return 'shipped';
        if (raw.includes('выполн') || raw === 'done') return 'done';
        return raw || 'pending';
      }
    };

    let orders = [{ id: 'A1', status: 'pending' }];
    let rendered = 0;
    let refreshed = 0;
    let openedOrders = 0;
    let openedProfile = 0;
    let cardListener = null;

    window.getNotificationOrders = () => orders.slice();
    window.getNotificationOrderKey = (order) => String(order.id || '');
    window.updateNotificationBadge = () => {};
    window.markCurrentNotificationsSeen = () => {};
    window.renderNotifications = () => { rendered += 1; };
    window.closeNotifications = () => {
      overlay.classList.values.delete('open');
      overlay.setAttribute('aria-hidden', 'true');
    };
    window.openOrders = async () => { openedOrders += 1; };
    window.openProfile = () => { openedProfile += 1; };
    window.loadOrdersFromSupabase = async () => { refreshed += 1; };
    window.createNotificationElement = () => ({
      addEventListener(type, fn, capture) {
        if (type === 'click' && capture === true) cardListener = fn;
      }
    });
    window.openNotifications = () => {
      overlay.classList.add('open');
      overlay.setAttribute('aria-hidden', 'false');
    };

    localStorage.setItem('seen', JSON.stringify(['A1']));
    vm.runInThisContext(fs.readFileSync('webapp/js/dz-post-order-confidence.js', 'utf8'));

    if (!window.DZ_POST_ORDER_CONFIDENCE) throw new Error('runtime did not boot');
    window.DZ_POST_ORDER_CONFIDENCE.refreshBadge();
    if (!badge.hidden) throw new Error('legacy seen migration created false unread');

    orders = [{ id: 'A1', status: 'shipped' }];
    window.DZ_POST_ORDER_CONFIDENCE.refreshBadge();
    if (badge.hidden || badge.textContent !== '1') throw new Error('status change did not become unread');

    window.markCurrentNotificationsSeen();
    if (!badge.hidden) throw new Error('mark seen did not clear status event');

    window.openNotifications();
    setTimeout(() => {
      if (refreshed !== 1) throw new Error('notification open did not refresh orders');
      if (rendered < 1) throw new Error('notification open did not rerender after refresh');
      window.createNotificationElement({ id: 'A1', status: 'shipped' });
      if (typeof cardListener !== 'function') throw new Error('notification card navigation was not patched');
      const event = { preventDefault() {}, stopImmediatePropagation() {} };
      cardListener(event);
      setTimeout(() => {
        if (openedOrders !== 1) throw new Error('notification did not open Orders');
        if (openedProfile !== 0) throw new Error('notification still opened generic Profile');
        console.log('P2_14_RUNTIME_BEHAVIOR_OK');
      }, 0);
    }, 0);
    """
)
result = subprocess.run(
    ["node", "-e", node_test],
    cwd=ROOT,
    text=True,
    capture_output=True,
    check=False,
)
require(result.returncode == 0, f"P2.14 runtime behavior failed:\n{result.stdout}\n{result.stderr}")
require("P2_14_RUNTIME_BEHAVIOR_OK" in result.stdout, "P2.14 runtime behavior proof missing")

print("STAGE_P2_14_POST_ORDER_CONFIDENCE_OK")
