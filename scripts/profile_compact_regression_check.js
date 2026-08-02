const fs = require('fs');

const index = fs.readFileSync('webapp/index.html', 'utf8');
const app = fs.readFileSync('webapp/js/marketplace-app.js', 'utf8');
const css = fs.readFileSync('webapp/css/profile-v2.css', 'utf8');
const api = fs.readFileSync('bot/api.py', 'utf8');
const bot = fs.readFileSync('bot/bot.py', 'utf8');
const sql = fs.readFileSync('sql/20260802_stage12_7_buyer_notification_preferences.sql', 'utf8');

const errors = [];
const requireText = (haystack, needle, label) => {
  if (!haystack.includes(needle)) errors.push(label);
};
const forbidText = (haystack, needle, label) => {
  if (haystack.includes(needle)) errors.push(label);
};

requireText(index, 'id="profileNotificationToggle"', 'notification toggle missing');
requireText(index, 'toggleProfileNotifications(this.checked)', 'notification toggle handler missing');
requireText(index, 'seller-profile-settings', 'seller settings button missing');
requireText(index, 'seller-profile-hero-actions', 'seller hero actions missing');
requireText(index, '<strong>Мои товары</strong>', 'seller products quick action missing');
requireText(index, '<strong>Статистика</strong>', 'seller stats quick action missing');
forbidText(index, '>Управление магазином<', 'duplicated management block still present');
forbidText(index, 'profileNotificationText', 'verbose notification text still present');
requireText(app, "apiJson('/notification-preferences'", 'notification API integration missing');
requireText(app, 'async function toggleProfileNotifications(enabled)', 'notification mutation missing');
requireText(css, '.profile-v2-switch input:checked', 'iOS-style switch CSS missing');
requireText(api, 'async def notification_preferences(request):', 'notification endpoint missing');
requireText(api, 'buyer_notifications_enabled(buyer_telegram_id)', 'buyer order confirmation is not preference-gated');
requireText(api, 'filter_notification_recipients', 'price-drop filtering missing');
requireText(bot, 'buyer_notifications_enabled(buyer_id)', 'bot order status is not preference-gated');
requireText(sql, 'enable row level security', 'notification table RLS missing');
requireText(sql, 'revoke all on table public.buyer_notification_preferences from anon', 'anon revoke missing');

if (errors.length) {
  console.error('Compact profile regression: FAILED');
  for (const error of errors) console.error(`- ${error}`);
  process.exit(1);
}
console.log('Compact profile regression: PASSED');
