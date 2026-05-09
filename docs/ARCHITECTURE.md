# MVP Architecture

Документ описывает фактическую архитектуру текущего MVP, без старых stub-режимов и без избыточной AI-оркестрации.

## Основные компоненты

- `frontend`: SPA на React + TypeScript + Vite.
- `backend`: FastAPI-приложение с REST API, metadata WebSocket и встроенным Yjs WebSocket provider.
- `postgres`: хранилище пользователей, проектов, notebook, ячеек и импортированных CSV-таблиц.
- `schema service`: backend-сервис, который читает структуру PostgreSQL и отдает снимок схемы для sidebar и SQL-AI.
- `ai pipeline`: минимальный линейный контур для `suggest` и `autocomplete`.

## Архитектурные границы

Backend использует фиксированное правило слоев:

`api -> services -> repositories -> models/db`

Это означает:

- роутеры принимают и сериализуют HTTP/WS-запросы;
- сервисы проверяют доступ и доменные правила;
- репозитории отвечают за SQLAlchemy-операции и границы записи;
- Pydantic-схемы фиксируют публичный API-контракт.

## Frontend

Frontend разделен на понятные зоны ответственности:

- `src/pages` и `src/components`: UI и композиция экранов;
- `src/hooks`: состояние, side effects, realtime/Yjs и AI autocomplete orchestration;
- `src/api`: единый HTTP-клиент к backend;
- `src/auth`: хранение токена и auth context;
- `src/config`: frontend env defaults (`VITE_API_BASE_URL`, `VITE_WS_URL`, `VITE_AI_MESSAGE_MAX_CHARS`);
- `src/lib`: небольшие UI/data helpers, например простая подготовка chart-данных;
- `src/types`: DTO и shared types для frontend-контрактов.

Потоки данных на frontend:

- данные загружаются через REST;
- структура notebook синхронизируется через `/ws/notebooks/{id}`;
- текст ячеек синхронизируется через `/ws/yjs/notebook-{id}`;
- AI-панель и autocomplete работают только через `src/api/aiApi.ts`.

## Backend

### Базовые подсистемы

- auth: JWT, `get_current_user`;
- projects/notebooks/cells: основной CRUD;
- notebook members: роли `owner`, `editor`, `viewer`;
- execution: запуск SQL, Python и R;
- schema service: получение снимка схемы БД и CSV import;
- realtime hub: fanout событий notebook;
- AI assistant: `suggest`, `autocomplete`, health.

### Хранение данных

В PostgreSQL сохраняются:

- `users`;
- `projects` с владельцем через `owner_id`;
- `notebooks`;
- `cells`, включая `source`, `output`, `execution_status`;
- `notebook_members`;
- импортированные CSV-таблицы и их метаданные.

## Выполнение ячеек

`ExecutionService` маршрутизирует выполнение по языку:

- SQL: `SQLRunner`;
- Python: `PythonProcessRunner` и отдельный `python_worker.py`;
- R: `RProcessRunner` через `Rscript`.

Принципы работы:

- выполнять код могут только `owner` и `editor`;
- статус ячейки меняется последовательно: `running -> succeeded` или `failed`;
- действуют лимиты на размер кода и timeout;
- SQL ограничен безопасным профилем для учебного MVP;
- ошибки возвращаются в понятной пользовательской форме.

## Realtime Collaboration

Realtime разделен на два канала.

### 1. Metadata channel

Адрес:

- `/ws/notebooks/{notebook_id}`

Назначение:

- создание, обновление, удаление и reorder ячеек;
- fanout событий notebook между клиентами;
- сервер проставляет `server_ts` и `source_client_id`.

### 2. Yjs channel

Адрес:

- `/ws/yjs/notebook-{notebook_id}`

Назначение:

- совместное редактирование `cell.source`;
- awareness для подключенных пользователей и курсоров;
- auth и проверка edit-access до подключения.

Такое разделение делает структуру notebook и текст ячеек независимыми и упрощает отладку.

## AI-подсистема

AI-контур намеренно сделан коротким и прозрачным.

### Провайдер и конфигурация

AI работает только через `ollama`.

Настройки берутся из `backend/app/core/ai_config.py`:

- `AI_PROVIDER=ollama`
- `OLLAMA_BASE_URL`
- `OLLAMA_MODEL`
- `OLLAMA_TIMEOUT_SECONDS`
- `AI_SUGGEST_HISTORY_MESSAGES`
- `AI_MESSAGE_MAX_CHARS`

Если конфигурация некорректна (`AI_PROVIDER` не `ollama`, пустой `OLLAMA_BASE_URL`, неположительные timeout/limits), backend завершается с ошибкой при старте. Если конфигурация валидна, но Ollama или модель временно недоступны, приложение продолжает работать, а AI health показывает `degraded`.

### Линейный AI flow

Фактический поток выглядит так:

1. frontend отправляет `AISuggestRequest` или `AIAutocompleteRequest`;
2. `AIAssistantService` проверяет доступ к `cell_id`;
3. если запрос SQL и `schema_context` не передан, backend пытается добавить снимок схемы БД;
4. `PromptBuilder` формирует явный prompt;
5. `OllamaAIService` вызывает локальный Ollama;
6. ответ провайдера нормализуется в DTO;
7. API возвращает безопасный результат или контролируемую ошибку.

### Что именно передается в AI

Для `suggest`:

- `user_prompt`;
- текущий код ячейки;
- часть истории сообщений AI-панели;
- `notebook_context`, если его явно передал frontend;
- `schema_context`, если он был передан или автоматически добавлен для SQL.

Для `autocomplete`:

- `prefix` и `suffix` вокруг курсора;
- `schema_context` для SQL-сценариев.

### Что AI не делает

- не строит скрытый notebook context на backend;
- не использует fallback provider;
- не использует runtime rate limiter;
- не возвращает несколько вариантов ответа;
- не применяет suggestion к коду автоматически.

## Ownership данных

### PostgreSQL

Источник истины для:

- проектов и notebook;
- состава и порядка ячеек;
- результатов выполнения;
- прав доступа;
- импортированных CSV-таблиц.

### Yjs

Источник истины для активного редактирования:

- live-текста `cell.source`;
- cursor/selection awareness.


## Запуск и конфигурация окружения

Для демонстрации основным считается Docker Compose запуск из корня репозитория. Compose поднимает три сервиса: `postgres`, `backend`, `frontend`. Backend стартует командой, которая последовательно выполняет миграции, demo seed и затем `uvicorn`.

Особенность текущей конфигурации: `docker-compose.yml` подключает корневой `./.env.example` как `env_file` для всех сервисов. Поэтому файл одновременно является примером и дефолтным demo-env для Compose. Для локального backend-запуска используется отдельный `backend/.env.example`, для frontend — `frontend/.env.example`.

Практические следствия:

- стандартный demo-запуск не требует предварительного `cp .env.example .env`;
- значения внутри контейнеров берутся из корневого `./.env.example`;
- shell-переменные перед `docker compose up` не переопределяют автоматически уже заданные значения из `env_file`;
- для проверки фактических env и портов используйте `docker compose config`.

## Наблюдаемость и устойчивость

Система рассчитана на демонстрационный режим:

- сбой AI не должен ломать notebook editing, execution и realtime;
- ошибки приводятся к безопасным HTTP-сообщениям;
- AI health можно показать комиссии отдельно;
- CSV import и schema browser имеют явные error-state и loading-state.

## Не-цели текущего MVP

- сложная распределенная AI-оркестрация;
- fallback на несколько AI-провайдеров;
- полноценная поддержка `ipynb`;
- production-grade sandboxing для всех языков;
- богатая аналитика и observability-слой поверх AI.
