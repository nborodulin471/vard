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

## Быстрый старт через Docker Compose

Рекомендуемый способ запуска для демонстрации — Docker Compose из корня репозитория.
Он поднимает PostgreSQL, backend и frontend, выполняет миграции и запускает demo seed.

Требования:

- Docker Engine / Docker Desktop с Compose plugin;
- свободные порты `5432`, `8000`, `5173` или переопределенные `POSTGRES_PORT`, `BACKEND_PORT`, `FRONTEND_PORT`;
- Ollama опциональна: без нее основной IDE-функционал работает, а AI переходит в degraded-режим.

```bash
docker compose up --build
```

После запуска:

- frontend: `http://localhost:5173`
- backend docs: `http://localhost:8000/docs`
- health: `http://localhost:8000/health`
- AI health: `http://localhost:8000/api/v1/ai/health` (требует Bearer-токен авторизованного пользователя)

При старте backend в compose автоматически выполняются:

1. `alembic upgrade head`
2. `python -m app.scripts.demo_seed`
3. `uvicorn app.main:app --reload`

Это значит, что демо-проект, notebook и тестовые пользователи появляются автоматически.

## Демо-аккаунты

- владелец: `demo@vard.local` / `DemoPass123!`
- редактор: `editor@vard.local` / `DemoPass123!`

### Что важно знать про env в Docker Compose

Текущий `docker-compose.yml` подключает переменные через:

```yaml
env_file:
  - ./.env.example
```

То есть для стандартного демо ничего копировать не нужно: Compose сразу использует `./.env.example`.
Если нужно изменить значения внутри контейнеров, например `OLLAMA_MODEL`, `JWT_SECRET_KEY` или `DEMO_*`, сейчас самый прямой способ — изменить `./.env.example` или поправить `env_file` в `docker-compose.yml` на свой файл.

Важно: команда вида `OLLAMA_MODEL=... docker compose up` не переопределяет автоматически значения, которые уже передаются в контейнеры через `env_file`.

Быстрая проверка итоговой конфигурации:

```bash
docker compose config
```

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
- `OLLAMA_MODEL=qwen3:8b`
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
ollama pull qwen3:8b
```

3. Запустить проект с настроенным `OLLAMA_BASE_URL` и `OLLAMA_MODEL`

Для Docker Compose значения по умолчанию уже лежат в корневом `./.env.example`:

```bash
OLLAMA_BASE_URL=http://host.docker.internal:11434
OLLAMA_MODEL=qwen3:8b
```

Если Ollama на хосте не запущена или модель не скачана, backend стартует, но `/api/v1/ai/health` покажет degraded-статус. Notebook editing, CRUD, execution и realtime при этом продолжают работать.

Пример для локального backend:

```bash
cd backend
AI_PROVIDER=ollama OLLAMA_BASE_URL=http://localhost:11434 OLLAMA_MODEL=qwen3:8b uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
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

Посмотреть состояние контейнеров:

```bash
docker compose ps
```

Логи backend/frontend:

```bash
docker compose logs -f backend
docker compose logs -f frontend
```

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

Локальный запуск полезен для разработки, но для демонстрации проще и надежнее использовать Docker Compose.

Перед локальным backend-запуском нужна доступная PostgreSQL-база. Самый простой вариант — поднять только БД из Compose:

```bash
docker compose up -d postgres
```

### Backend

Linux/macOS:

```bash
cd backend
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
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
python -m app.scripts.demo_seed
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Если нужен запуск R-ячеек локально, в системе должен быть доступен `Rscript`. В Docker backend он устанавливается в образе автоматически.

### Frontend

Linux/macOS:

```bash
cd frontend
npm ci
cp .env.example .env
npm run dev
```

Windows PowerShell:

```powershell
cd frontend
npm ci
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
|     |- config
|     |- hooks
|     |- lib
|     |- pages
|     `- types
|- docs
`- docker-compose.yml
```


## Troubleshooting запуска

- `permission denied while trying to connect to the docker API`: пользователь не видит группу `docker`. Перелогиньтесь после `sudo usermod -aG docker <user>` или запускайте Docker через Docker Desktop.
- `port is already allocated`: занят один из портов `5432`, `8000`, `5173`. Измените `POSTGRES_PORT`, `BACKEND_PORT` или `FRONTEND_PORT` в корневом env-файле.
- Backend работает, но AI недоступен: проверьте `ollama list`, наличие модели `qwen3:8b` и `/api/v1/ai/health`. Это не блокирует основной демо-сценарий.
- Нужно начать демо с чистой БД: `docker compose down -v && docker compose up --build`.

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
