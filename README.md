# Telegram Message Watcher & Backup

Полноценный набор для развёртывания телеграм‑бота, который:

- Подключается к вашему аккаунту через MTProto (Telethon) и отслеживает входящие сообщения, редактирования и удаления.
- Сохраняет текст и медиа в SQLite, даёт веб‑дашборд и команды бота для просмотра истории.
- Сохраняет одноразовые сообщения и пересылает их вам в личку.
- Может автоматически выгружать медиа в Google Drive (OAuth или сервисный аккаунт).

## Структура

```
release/
├── bot.py                  # Точка входа, запускает Telethon, aiogram и FastAPI
├── config.py               # Читает переменные окружения и валидирует конфигурацию
├── dashboard.py            # FastAPI-приложение с HTML-дашбордом (Jinja2)
├── drive_uploader.py       # Загрузчик медиа на Google Drive
├── notifier.py             # Отправка сообщений и медиа владельцу через aiogram
├── storage.py              # Слой сохранения в SQLite + вспомогательные операции
├── watcher.py              # Обработчики событий Telethon (новые/удалённые/отредактированные)
├── templates/              # Jinja2-шаблоны для веб-интерфейса
├── requirements.txt        # Зависимости проекта
└── .env.example            # Шаблон переменных окружения
```

## Требования

Минимальный набор перед запуском:

- **Python 3.10+**. Проверить можно командой `python --version`. Если версии меньше — обновите Python.
- **Telegram API ID/API Hash.** Получаются на [my.telegram.org](https://my.telegram.org/).
- **Bot Token** от [@BotFather](https://t.me/BotFather).
- **Числовой ID владельца** (узнаётся у [@userinfobot](https://t.me/userinfobot)).
- **Google Cloud проект с Google Drive API** (если нужна выгрузка на диск).
- Доступ к БД не нужен: используется встроенный SQLite, файлы `data/*` создаются автоматически.

## Подробная инструкция (для тех, кто делает впервые)

### 1. Получаем данные Telegram

1. Зайдите на [my.telegram.org](https://my.telegram.org/), авторизуйтесь по номеру телефона.
2. Выберите пункт **API Development tools**.
3. Заполните форму: произвольное название и короткое имя, платформа `Desktop`. После сохранения справа появятся `App api_id` и `App api_hash`.
4. Сохраните оба значения — они понадобятся в `.env`.

### 2. Создаём бота у BotFather

1. Откройте [@BotFather](https://t.me/BotFather).
2. Команда `/newbot` → придумайте имя и уникальный `username`.
3. BotFather пришлёт токен вида `123456:ABC...` — это `TELEGRAM_BOT_TOKEN`.

### 3. Узнаём свой Telegram ID

1. Напишите боту [@userinfobot](https://t.me/userinfobot).
2. Первое число в ответе — ваш `OWNER_TELEGRAM_ID`.

### 4. Клонируем проект и создаём окружение

```bash
git clone https://github.com/<your-account>/<your-repo>.git
cd <your-repo>/release
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# Linux/macOS
source .venv/bin/activate
```

### 5. Устанавливаем зависимости

```bash
pip install -r requirements.txt
```

### 6. Заполняем настройки

1. Скопируйте файл `.env.example` → `.env`.
2. Заполните обязательные переменные (см. таблицу ниже). Если какой-то параметр временно не нужен, оставьте пустым.
3. Значение `DASHBOARD_TOKEN` придумайте сами — длинная случайная строка, храните в секрете.

Для Windows можно вводить переменные прямо в PowerShell перед запуском: 

```powershell
$env:TELEGRAM_API_ID = "123456"
$env:TELEGRAM_API_HASH = "abcd1234"
# ...и т.д.
```

### 7. Первый запуск бота

```bash
python bot.py
```

Во время старта произойдёт следующее:

- Telethon предложит ввести номер телефона → код подтверждения придёт в Telegram (обычно от пользователя “Telethon”).
- При включённом Google OAuth в консоли появится ссылка. Перейдите по ней, выберите свой аккаунт и нажмите **Продолжить** → **Разрешить**. После этого откроется страница `localhost` с подтверждением, а файл токена сохранится автоматически.
- В телеграм-боте появится сообщение «Мониторинг запущен» — всё работает.

### 8. Проверяем команды и веб-интерфейс

- Команда `/dashboard` пришлёт ссылку вида `http://127.0.0.1:8080/?token=...`. Перейдите по ней в браузере (если доступ нужен извне — поменяйте `DASHBOARD_HOST` на `0.0.0.0` и организуйте проброс порта).
- Команда `/cloud <chat_id> <message_id>` подскажет, выгрузился ли файл в Google Drive.
- Для диагностики смотрите логи в консоли, где запущен `bot.py`.

## Настройка переменных

| Имя | Обязателен | Описание |
| --- | --- | --- |
| `TELEGRAM_API_ID` | Да | Числовой API ID, берётся с [my.telegram.org](https://my.telegram.org). |
| `TELEGRAM_API_HASH` | Да | API hash оттуда же. |
| `TELEGRAM_BOT_TOKEN` | Да | Токен от @BotFather. |
| `OWNER_TELEGRAM_ID` | Да | Ваш numeric ID (узнать у @userinfobot). |
| `TELETHON_SESSION_NAME` | Нет | Имя файла сессии MTProto (`user` по умолчанию). |
| `DATABASE_PATH` | Нет | Путь до SQLite (по умолчанию `data/messages.db`). |
| `MEDIA_ROOT` | Нет | Каталог для сохранения медиа. |
| `DASHBOARD_HOST`/`PORT` | Нет | Адрес и порт веб-дашборда (по умолчанию 127.0.0.1:8080). |
| `DASHBOARD_TOKEN` | Да | Секрет, добавляется в URL (`?token=...`) или заголовок `X-Auth-Token`. |
| `GOOGLE_AUTH_METHOD` | Нет | `oauth` (рекомендуется) либо `service_account`. |
| `GOOGLE_SERVICE_ACCOUNT_FILE` | Зависит | JSON ключ сервисного аккаунта, обязателен для `service_account`. |
| `GOOGLE_OAUTH_CLIENT_SECRETS` | Зависит | Файл `client_secret.json` от OAuth клиента (тип Desktop app). |
| `GOOGLE_OAUTH_TOKEN_FILE` | Нет | Где хранить выданный токен (`data/google_token.json`). |
| `GOOGLE_DRIVE_FOLDER_ID` | Нет | ID папки Google Drive, куда загружать медиа. |
| `GOOGLE_UPLOAD_INTERVAL` | Нет | Интервал фоновой загрузки в секундах (минимум 60). |

## Настройка Google Drive — пошагово (OAuth, рекомендуемый вариант)

> Этот режим использует ваш личный Google‑аккаунт. Все файлы занимают вашу квоту, никаких дополнительных прав не требуется.

1. Зайдите в [Google Cloud Console](https://console.cloud.google.com/) под своим аккаунтом.
2. Вверху выберите или создайте проект. Если запускаете впервые — нажмите **Select a project** → **New Project**.
3. Перейдите в **APIs & Services → Library**, найдите `Google Drive API`, нажмите **Enable**.
4. Откройте **Google Auth Platform → OAuth consent screen**:
   - Тип приложения — **External**.
   - `App name` можно указать, например, `Telegram Backup Bot`.
   - `User support email` и `Developer contact information` — ваш Gmail.
   - На шаге Scopes ничего добавлять не нужно.
   - На шаге Test users добавьте адреса, под которыми будете входить (обычно достаточно вашего почтового ящика).
5. Перейдите в раздел **Clients**, нажмите **Create OAuth client** → тип **Desktop app**.
6. Скачайте сгенерированный файл `client_secret_*.json`. Поместите его в каталог проекта и пропишите путь в `GOOGLE_OAUTH_CLIENT_SECRETS`.
7. При первом запуске `python bot.py` в консоли появится ссылка авторизации. Перейдите по ней, подтвердите доступ, дождитесь сообщения, что авторизация успешна. В каталоге `data` появится `google_token.json` — его храните в секрете.
8. Проверить работу можно, отправив себе медиа с таймером и убедившись, что через некоторое время в папке Google Drive появляется файл.

## Настройка Google Drive (Service Account)

Имеет смысл только в Google Workspace/Shared Drive:

1. Создайте сервисный аккаунт → скачайте ключ JSON.
2. В Google Drive создайте общий диск или папку и поделитесь с сервисным аккаунтом (роль Editor).
3. Установите `GOOGLE_AUTH_METHOD=service_account`, `GOOGLE_SERVICE_ACCOUNT_FILE=<путь>`, `GOOGLE_DRIVE_FOLDER_ID=<ID папки>`.

## Управление ботом

- `/history <chat_id> <message_id>` — история текста и пересылка текущего медиа.
- `/dashboard` — быстрый линк на веб-интерфейс (включая токен).
- `/cloud <chat_id> <message_id>` — проверка статуса выгрузки в Drive.

Дашборд: `http://<host>:<port>/?token=<DASHBOARD_TOKEN>`. Есть фильтры по chat_id, наличию медиа и текстовый поиск.

## Безопасность

- Никогда не коммитьте `.env`, реальный `config.py` с секретами или файлы `*.session`. Добавьте их в `.gitignore`.
- Ограничьте доступ к дашборду firewall'ом/VPN или настройте реверс‑прокси с базовой авторизацией.
- Помните, что Telethon клиент действует от имени вашего аккаунта: запускайте на доверенном сервере и храните сессии в защищённом месте.

## Отладка

- Сбор логов: библиотека выводит базовые сообщения в stdout. Если запускаете как службу, используйте supervisor/systemd и перенаправление логов.
- Проверка зависимостей: `pip check`.
- Обновление токена OAuth: удалите файл `GOOGLE_OAUTH_TOKEN_FILE` и перезапустите бот — появится новая ссылка авторизации.
- Если Telethon попросил подтверждение повторно — файл `user.session` был удалён. Запустите бот, введите код повторно.
- Проверка зависимостей: `pip check`.
- Обновление токена OAuth: удалите файл `GOOGLE_OAUTH_TOKEN_FILE` и перезапустите бот — появится новая ссылка авторизации.

## Лицензия

Выберите подходящую лицензию (MIT/BSD/etc.) перед публикацией в GitHub и добавьте файл `LICENSE`.
