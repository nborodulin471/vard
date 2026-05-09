# Backend

Backend реализован на FastAPI и отвечает за:

- аутентификацию по JWT;
- CRUD для проектов, notebook и ячеек;
- выполнение SQL, Python и R;
- импорт CSV и получение схемы БД;
- AI endpoints для `suggest` и `autocomplete`;
- realtime-синхронизацию notebook и Yjs-подключения.

## Основные endpoint-группы

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /api/v1/auth/me`
- `GET/POST/PATCH/DELETE /api/v1/projects`
- `GET/POST/PATCH/DELETE /api/v1/notebooks`
- `GET/POST/PATCH/DELETE /api/v1/cells`
- `POST /api/v1/cells/{cell_id}/execute`
- `GET /api/v1/schema`
- `POST /api/v1/schema/import-csv`
- `GET /api/v1/schema/csv-imports`
- `DELETE /api/v1/schema/csv-imports/{table_name}`
- `POST /api/v1/ai/suggest`
- `POST /api/v1/ai/autocomplete`
- `GET /api/v1/ai/health`

Realtime endpoint-ы:

- `ws://<host>:8000/ws/notebooks/{notebook_id}`: события по структуре notebook;
- `ws://<host>:8000/ws/yjs/notebook-{notebook_id}`: совместное редактирование `cell.source`.

## Локальный запуск

Перед запуском backend нужна PostgreSQL-база. Для разработки можно поднять только БД из корня репозитория:

```bash
docker compose up -d postgres
```

После этого backend можно запускать локально из каталога `backend`.

Linux/macOS:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
python -m app.scripts.demo_seed
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
python -m app.scripts.demo_seed
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Если нужен запуск R-ячеек вне Docker, в системе должен быть доступен `Rscript`. В Docker-образе backend `Rscript` устанавливается через `r-base-core`.

## Demo seed

Скрипт `python -m app.scripts.demo_seed` подготавливает:

- двух пользователей (`owner` и `editor`);
- демо-проект и notebook;
- стартовые markdown/python/sql/r ячейки;
- таблицу `public.demo_sales`.

Seed идемпотентен и подходит для повторяемой демонстрации.

## Миграции

```bash
alembic revision --autogenerate -m "message"
alembic upgrade head
alembic downgrade -1
```

Коммитнутые миграции в `alembic/versions` не редактируются вручную.

## Docker Compose запуск

Основной демо-запуск выполняется из корня репозитория:

```bash
docker compose up --build
```

В compose backend автоматически выполняет:

1. `alembic upgrade head`;
2. `python -m app.scripts.demo_seed`;
3. `uvicorn app.main:app --host $APP_HOST --port $APP_PORT --reload`.

Compose берет переменные окружения из корневого `./.env.example`. Файл `backend/.env.example` предназначен для локального запуска backend без Docker.

## AI-конфигурация

AI в backend работает только через `ollama`. Конфигурация находится в `app/core/ai_config.py`.

Ключевые переменные:

- `AI_PROVIDER=ollama`
- `OLLAMA_BASE_URL`
- `OLLAMA_MODEL`
- `OLLAMA_TIMEOUT_SECONDS`
- `OLLAMA_LOG_IO`
- `OLLAMA_LOG_MAX_CHARS`
- `AI_SUGGEST_HISTORY_MESSAGES`
- `AI_MESSAGE_MAX_CHARS`

Поведение:

- конфигурация валидируется при старте приложения;
- при недоступности Ollama backend продолжает работу, но AI health переходит в `degraded`;
- fallback provider не используется.

## Тесты

Запустить все backend-тесты из каталога `backend`:

```bash
pytest -q
```

Если в свежем локальном окружении `pytest` не установлен, добавьте его отдельно:

```bash
pip install pytest
```

`pytest` сейчас не входит в `requirements.txt`, потому что runtime-зависимости backend и dev/test-зависимости не разделены отдельным файлом.

### Live AI integration tests

Тесты реального Ollama находятся в `tests/test_ai_ollama_live_integration.py` и помечены:

- `ai_integration`
- `ollama_live`

Нужные переменные окружения:

```bash
AI_PROVIDER=ollama
OLLAMA_BASE_URL=http://host.docker.internal:11434
OLLAMA_MODEL=qwen3:8b
```

Как проверить доступность модели:

```bash
ollama list
curl http://localhost:11434/api/tags
```

Запуск только live AI тестов:

```bash
pytest -q tests/test_ai_ollama_live_integration.py -m "ai_integration and ollama_live"
```

Если Ollama недоступен, эти тесты корректно пропускаются, а не падают.
