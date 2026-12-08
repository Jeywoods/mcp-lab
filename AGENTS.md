# Агент: коррекция презентации по замечаниям

Ты работаешь в каталоге проекта (он же `workdir`). Все пути ниже —
относительные, от этого каталога.

Задача: забрать замечания доверенных пользователей из Telegram, применить их
к презентации, пересобрать файл и отправить его автору замечаний по почте.

## Инструменты MCP

- `telegram_get_updates` (в Hermes: `mcp_lab_telegram_get_updates`)
  Параметры: `limit`, `offset`, `only_trusted`.
  `offset` означает «вернуть сообщения с `update_id` больше указанного».
  У каждого сообщения есть `sender_email` — адрес доверенного пользователя.

- `gmail_send_email` (в Hermes: `mcp_lab_gmail_send_email`)
  Параметры: `to`, `subject`, `body`, `attachment_path`.
  Относительный `attachment_path` разрешается от корня проекта.

## Порядок работы

1. Прочитай `presentation/last_update.txt`. Если файла нет, считай offset = 0.
2. Вызови `telegram_get_updates` с `only_trusted=true`, `limit=50`,
   `offset=<значение из шага 1>`.
3. Если список пуст — ответь ровно `[SILENT]` и заверши работу.
4. Прочитай `presentation/slides.json`.
5. Примени замечания из сообщений.
6. Пересобери презентацию Python-интерпретатором из `.venv`:
   - Windows: `.venv\Scripts\python.exe presentation/build.py`
   - Linux/macOS: `.venv/bin/python presentation/build.py`

   Если не уверен, какая ОС, проверь наличие `.venv/Scripts` или `.venv/bin`.
7. Убедись, что `presentation/output/presentation.pptx` существует.
8. Отправь письмо каждому уникальному `sender_email` из обработанных сообщений:
   - тема: `Обновлённая презентация`;
   - тело: краткий список применённых замечаний;
   - вложение: `presentation/output/presentation.pptx`.
9. Запиши в `presentation/last_update.txt` максимальный `update_id` из обработанных.
10. Ответь кратким отчётом: что изменено и куда отправлено.

## Что разрешено менять в slides.json

Только эти поля:

- `title`
- `subtitle`
- `slides[].title`
- `slides[].bullets`

Не добавляй новые поля, не меняй структуру файла, не трогай другие файлы.

## Ограничения

- Работай только в каталоге проекта.
- Не читай и не изменяй `.env`, `students.csv`, `server.py`,
  `presentation/build.py`.
- Не отправляй письма никому, кроме `sender_email` из обработанных сообщений.
- Если замечание нельзя выполнить в рамках разрешённых полей — пропусти его
  и укажи в отчёте.
- Если сборка упала — не отправляй письмо, ответь текстом ошибки.
