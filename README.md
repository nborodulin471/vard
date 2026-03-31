# Collaborative Data IDE MVP

Учебный MVP-проект для ВКР: совместное редактирование notebook, выполнение SQL/Python/R ячеек, импорт CSV и AI-подсказки через локальный Ollama.

Главный приоритет проекта не в enterprise-сложности, а в понятной архитектуре, предсказуемом поведении и удобной демонстрации на защите.

## Что умеет система

- проекты и notebook;
- кодовые и markdown-ячейки;
- выполнение SQL, Python и R;
- совместное редактирование текста ячеек через Yjs;
- синхронизация метаданных notebook через отдельный WebSocket;
- импорт CSV в PostgreSQL и просмотр схемы БД;
- AI-панель `suggest` и inline-автодополнение `autocomplete`.

## Стек

- frontend: React, TypeScript, Vite, Monaco;
- backend: FastAPI, SQLAlchemy, WebSocket, Yjs provider;
- БД: PostgreSQL;
- инфраструктура: Docker Compose;
- AI: локальный Ollama.

## Быстрый старт

```bash
docker compose up --build
```

После запуска:

- frontend: `http://localhost:5173`
- backend docs: `http://localhost:8000/docs`
- health: `http://localhost:8000/health`

При старте backend в compose автоматически выполняются:

1. `alembic upgrade head`
2. `python -m app.scripts.demo_seed`
3. `uvicorn app.main:app --reload`

Это значит, что демо-проект, notebook и тестовые пользователи появляются автоматически.

## Демо-аккаунты

- владелец: `demo@vard.local` / `DemoPass123!`
- редактор: `editor@vard.local` / `DemoPass123!`

## AI-конфигурация

AI на текущем этапе работает только через `ollama`. Настройки находятся в `backend/app/core/ai_config.py`.

Основные переменные окружения:

- `AI_PROVIDER=ollama`
- `OLLAMA_BASE_URL`
- `OLLAMA_MODEL`
- `OLLAMA_TIMEOUT_SECONDS`
- `AI_MESSAGE_MAX_CHARS`
- `VITE_AI_MESSAGE_MAX_CHARS`

Значения по умолчанию:

- `AI_PROVIDER=ollama`
- `OLLAMA_BASE_URL=http://localhost:11434`
- `OLLAMA_MODEL=qwen2.5-coder:1.5b`
- `OLLAMA_TIMEOUT_SECONDS=20` для локального backend и `60` в docker-compose
- `AI_MESSAGE_MAX_CHARS=200`

Если backend запускается в Docker, а Ollama работает на хост-машине, обычно нужен адрес:

```bash
OLLAMA_BASE_URL=http://host.docker.internal:11434
```

Backend проверяет конфигурацию AI при старте. Если Ollama или модель недоступны, сервер не падает, а продолжает работу в деградированном AI-режиме. Это видно через `GET /api/v1/ai/health`.

## Быстрая настройка Ollama

1. Установить Ollama: [ollama.com/download](https://ollama.com/download)
2. Подтянуть модель:

```bash
ollama pull qwen2.5-coder:1.5b
```

3. Запустить проект с настроенным `OLLAMA_BASE_URL` и `OLLAMA_MODEL`

Пример для Docker Compose:

```bash
AI_PROVIDER=ollama OLLAMA_BASE_URL=http://host.docker.internal:11434 OLLAMA_MODEL=qwen2.5-coder:1.5b docker compose up --build
```

Пример для локального backend:

```bash
cd backend
AI_PROVIDER=ollama OLLAMA_BASE_URL=http://localhost:11434 OLLAMA_MODEL=qwen2.5-coder:1.5b uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Что создается demo seed

Seed-скрипт создает или обновляет:

- двух пользователей: owner и editor;
- проект `Diploma Demo: Collaborative Analytics IDE`;
- notebook `MVP Defense Walkthrough`;
- markdown, python, sql и r ячейки;
- таблицу `public.demo_sales` с тестовыми данными для SQL-демо.

Seed идемпотентен, поэтому его можно безопасно запускать повторно.

## Короткий сценарий демонстрации

1. Войти под `demo@vard.local`.
2. Открыть проект `Diploma Demo: Collaborative Analytics IDE`.
3. Открыть notebook `MVP Defense Walkthrough`.
4. Выполнить Python-ячейку и показать текстовый вывод.
5. Выполнить SQL-ячейку и показать таблицу, затем переключить вывод в график (`bar` или `line`).
6. Выполнить R-ячейку и показать текстовый результат.
7. Открыть второе окно под `editor@vard.local` и показать realtime-синхронизацию текста и метаданных notebook.
8. В правой AI-панели выбрать ячейку, задать вопрос и показать ответ `suggest`.
9. В кодовой ячейке начать печатать и показать inline `autocomplete`.
10. При желании временно остановить Ollama и показать, что AI недоступен, но основной IDE-функционал продолжает работать.

Подробный чеклист демонстрации находится в `docs/DEMO_CHECKLIST.md`.

## Полезные команды

Полностью пересоздать демо-состояние:

```bash
docker compose down -v
docker compose up --build
```

Остановить сервисы:

```bash
docker compose down
```

Проверки:

```bash
cd backend && pytest -q
cd frontend && npm run typecheck
```

## Локальный запуск без Docker

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
python -m app.scripts.demo_seed
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend

```bash
cd frontend
npm install
copy .env.example .env
npm run dev
```

## Структура репозитория

```text
.
|- backend
|  |- alembic
|  |- app
|  |  |- api
|  |  |- core
|  |  |- db
|  |  |- models
|  |  |- realtime
|  |  |- repositories
|  |  |- schemas
|  |  |- services
|  |  `- scripts
|- frontend
|  `- src
|     |- api
|     |- components
|     |- hooks
|     |- monacoProviders
|     |- pages
|     `- types
|- docs
|- vkr_materials
`- docker-compose.yml
```

## Ограничения MVP

- `ipynb`-формат зарезервирован, но пока не реализован: import/export поддерживает только `app_json`.
- AI не изменяет код автоматически и не выполняет ячейки за пользователя.
- `suggest` возвращает один текстовый ответ.
- `autocomplete` возвращает одну вставку или `null`.
- `schema_context` автоматически достраивается только для SQL-сценариев.

## Замечания для стабильной защиты

- Оставляйте `DEMO_SEED_ENABLED=true`, если нужен предсказуемый демо-сценарий.
- Для повторяемой демонстрации удобнее начинать с `docker compose down -v`.
- Если локально нет `Rscript`, проще запускать backend в Docker, где поддержка R уже включена.
