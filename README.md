# MCP-сервер: Telegram + Gmail

MCP-сервер на Python с транспортом Streamable HTTP. Даёт агенту Hermes
инструменты Telegram и Gmail, проверяет пользователя по ФИО и коду из письма,
а затем позволяет править презентацию по замечаниям и отправлять результат
на почту.

Код не зависит от ОС: Windows, Linux и macOS. Отличаются только команды
активации venv и пути к интерпретатору.

## Требования

- Python 3.10+
- Токен Telegram-бота ([@BotFather](https://t.me/BotFather), `/newbot`)
- Gmail с двухэтапной аутентификацией и паролем приложения
- Hermes Agent и ключ DeepSeek (для сценария с агентом)

## Установка

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Linux / macOS:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
```

Заполнить `.env`:

| Переменная | Значение |
|---|---|
| `TELEGRAM_BOT_TOKEN` | токен от BotFather |
| `GMAIL_USER` | полный адрес Gmail |
| `GMAIL_APP_PASSWORD` | 16-значный пароль приложения |
| `DEEPSEEK_API_KEY` | ключ DeepSeek (нужен Hermes, серверу не требуется) |
| `MCP_HOST` | `127.0.0.1` локально, `0.0.0.0` на сервере |
| `MCP_ALLOWED_HOSTS` | реальные Host через запятую, если сервер не на localhost |
| `MCP_ALLOWED_ORIGINS` | реальные Origin через запятую, если нужно |

Пароль приложения: `myaccount.google.com/apppasswords`. Обычный пароль
аккаунта для SMTP не подходит, нужна включённая 2FA.

## Список студентов

Файл `students.csv` с колонками `full_name,email` — реальные данные, в git не
коммитится. В репозитории лежит только `students.example.csv` с выдумками.

```csv
full_name,email
Иванов Иван Иванович,ivan.ivanov@example.com
```

Для демонстрации email «студента» должен быть ящиком, к которому есть доступ:
на него приходит код верификации.

## Запуск

Windows:

```powershell
.\.venv\Scripts\python.exe server.py
```

Linux / macOS:

```bash
.venv/bin/python server.py
```

Сервер слушает `http://127.0.0.1:8000/mcp` по умолчанию. Пока
`TELEGRAM_BOT_TOKEN` пуст, poller не запускается, но инструменты доступны.

### Запуск на внешнем адресе

В `.env`:

```
MCP_HOST=0.0.0.0
MCP_ALLOWED_HOSTS=example.com:8000,10.0.0.5:8000
MCP_ALLOWED_ORIGINS=http://example.com:8000
```

Без `MCP_ALLOWED_HOSTS` защита от DNS rebinding отклонит запросы с чужим
заголовком Host.

## Инструменты

| Инструмент | Назначение |
|---|---|
| `telegram_send_message` | отправить сообщение по `chat_id` или `@username` |
| `telegram_get_updates` | последние сообщения; по умолчанию только доверенные, с `sender_email` |
| `gmail_send_email` | отправить письмо, опционально с вложением |
| `ping` | проверка живости |

## Верификация

1. Пользователь пишет боту: `Я Иванов Иван Иванович`.
2. Сервер ищет ФИО в списке (нормализация пробелов и регистра).
3. На email из списка уходит 6-значный код, действует 10 минут.
4. Пользователь вводит код, даётся 3 попытки.
5. Успех: `chat_id` сохраняется в SQLite как доверенный и переживает перезапуск.

Сообщения недоверенных пользователей сохраняются с `trusted = 0` и не попадают
агенту при `only_trusted = True`.

## Презентация

Windows:

```powershell
.\.venv\Scripts\python.exe presentation\build.py
```

Linux / macOS:

```bash
.venv/bin/python presentation/build.py
```

Собирает `presentation/output/presentation.pptx` из `presentation/slides.json`.
Агент правит JSON и пересобирает файл, а не редактирует бинарник.

## Hermes

Установка:

- Windows: `irm https://hermesagent.com/install.ps1 -OutFile hermes-install.ps1`
  и `powershell -ExecutionPolicy Bypass -File .\hermes-install.ps1 -SkipBrowser -InstallGatewayService`
- Linux / macOS: `curl -fsSL https://hermesagent.com/install.sh | bash`

Модель:

```bash
hermes config set DEEPSEEK_API_KEY sk-...
hermes model
```

Подключение сервера:

```bash
hermes mcp add lab --url http://127.0.0.1:8000/mcp
hermes mcp test lab
```

На вопрос об аутентификации отвечать `n`: сервер слушает localhost без токена.

Задачи (`--workdir` — абсолютный путь к проекту):

```bash
hermes cron create "0 9 * * *" "Обработай замечания из Telegram по инструкции AGENTS.md" --name "presentation-fix-daily" --workdir /path/to/mcp-lab
hermes cron run presentation-fix-daily
```

`0 9 * * *` — ежедневно в 09:00 (рабочий режим). `hermes cron run` — немедленный
запуск той же задачи (демонстрационный режим). Инструкция для агента лежит в
`AGENTS.md`, Hermes подхватывает её благодаря `--workdir`.

## Тесты

Windows:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tests\smoke_mcp.py
```

Linux / macOS:

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python tests/smoke_mcp.py   # нужен запущенный сервер
```

## Безопасность

- Секреты только в `.env`, файл в `.gitignore`.
- Коды верификации не пишутся в логи.
- Пароль приложения Gmail отзывается отдельно и не даёт доступа к аккаунту.
- По умолчанию сервер слушает `127.0.0.1`; при выносе наружу задай
  `MCP_ALLOWED_HOSTS` и закрой порт фаерволом или туннелем.
