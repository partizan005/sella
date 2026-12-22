# Визуальное превью DZ (Telegram Mini App) без платного сервера

Локальный режим для визуальной проверки интерфейса DZ на iPhone через Telegram
Mini App. Работает на демо-данных: production-бэкенд, Supabase и nevo-api не
используются, внешние запросы блокируются CSP.

## Что это

- `scripts/visual_preview_server.py` — stdlib-сервер (Python 3, без зависимостей):
  отдаёт `webapp/` и локальные демо-ответы на все API-пути (`/public/*`,
  `/seller*`, `/my-orders`, `/reviews/public` и др.) с одного origin.
- `scripts/visual_preview_demo_data.py` — демо-каталог: 6 товаров, 5 категорий,
  3 баннера, демо-продавец (id 900001, тестовые данные).
- `webapp/assets/` — демо-фото (баннеры, категории, товары).
- Файлы `webapp/` не изменяются: подмена `config.js`, inline-конфига и картинок
  Supabase делается в памяти при отдаче.

Безопасность:

- CSP `connect-src 'self'` — запросы к Supabase/nevo-api из браузера невозможны.
- Заглушка `telegram-web-app.js` отдаётся ТОЛЬКО обычному браузеру (по
  User-Agent). Реальный Telegram-клиент получает 302 на официальный
  `https://telegram.org/js/telegram-web-app.js`, поведение в Telegram не меняется.
- Сервер никогда не делает исходящих запросов.

## Быстрый старт (Windows 11, PowerShell)

Нужен Python 3.10+ (`python --version`).

```powershell
git clone https://github.com/partizan005/sella.git
cd sella
git checkout stage-dz-visual-preview
python scripts\visual_preview_server.py --port 8081
```

Откройте `http://127.0.0.1:8081/webapp/index.html` — превью в браузере
(плейсхолдеры вместо фото — норма: фото показываются только на https, см. ниже).

## Проверка на iPhone через Telegram (без платного сервера)

1. Запустите сервер с самоподписанным TLS (для cloudflared достаточно http):

   ```powershell
   python scripts\visual_preview_server.py --port 8081
   ```

2. В втором окне PowerShell поднимите туннель (бесплатно, без регистрации):

   ```powershell
   cloudflared tunnel --url http://127.0.0.1:8081
   ```

   Установить: `winget install Cloudflare.cloudflared`.
   В выводе появится адрес вида `https://<случайное-имя>.trycloudflare.com` —
   он стабилен, пока работает команда.

3. На iPhone (в том же Telegram-аккаунте, что и тестовый бот) отправьте боту
   ссылку на мини-приложение этого адреса или откройте бот-меню. Так как адрес
   https, `safeHttpsUrl` пропустит демо-фото, и Mini App покажется с картинками.

   Альтернатива без бота: открыть https-адрес в Safari и подтвердить открытие
   в Telegram.

## Локальная проверка фото без Telegram (необязательно)

Фото проходят `safeHttpsUrl` только на https-origin. Для локальной проверки с
картинками:

```powershell
openssl req -x509 -newkey rsa:2048 -keyout vp-key.pem -out vp-cert.pem -days 2 -nodes -subj "/CN=127.0.0.1"
python scripts\visual_preview_server.py --port 8443 --certfile vp-cert.pem --keyfile vp-key.pem
```

Откройте `https://127.0.0.1:8443/webapp/index.html` и примите самоподписанный
сертификат (в Chrome: «Дополнительно» → «Перейти на сайт»).

## Ограничения демо-режима

- Все мутации (заказы, оплата, загрузка медиа) возвращают 501
  `PREVIEW_DEMO` — превью только для визуальной проверки.
- Заказы, возвраты, избранное, аналитика — пустые наборы данных.
- Демо-id (продавец 900001, пользователь 900001) зарезервированы под тесты и
  не пересекаются с production-данными.
- `X-Telegram-Init-Data` из заглушки — фейковый (hash `0000preview0000`),
  бэкенд его никогда не видит: сервер не пересылает запросы наружу.
