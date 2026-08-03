# Stage 12.8 — Native profile settings

## Purpose

Bring the lower profile sections closer to Telegram/iOS language and interaction patterns without changing seller permissions, order logic, notification security, or the profile hierarchy introduced in Stages 12.5–12.7.

## Changes

- Renamed the owner-only section label to `NEVO`.
- Renamed `Супер Админ` to `Управление платформой`.
- Replaced the technical subtitle with `Продавцы, заказы и безопасность`.
- Renamed `Приложение` to `Настройки`.
- Replaced the binary theme switch with an `Оформление` row and native bottom sheet.
- Added three appearance modes: follow Telegram theme (with system fallback), light, and dark.
- Preserved legacy `nevo_theme` storage while adding `nevo_theme_mode` for compatibility.
- Renamed `На экран телефона` to `Добавить на экран «Домой»`.
- Renamed `Возврат и обмен` in the profile menu to `Помощь с заказом` and added a concise subtitle.
- Added a concise support subtitle.
- Updated frontend runtime to `3C.24.0`.

## Security notes

- No new backend endpoint or browser trust boundary was added.
- Theme state remains local presentation data only.
- The superadmin action still uses the existing server-verified access path.
- No direct Supabase access was added.
- No user-generated content is interpolated into the new static sheet.

## Verification

Run:

```powershell
node --check webapp\js\marketplace-app.js
node scripts\profile_native_settings_regression_check.js
node scripts\profile_compact_regression_check.js
node scripts\seller_profile_regression_check.js
```
