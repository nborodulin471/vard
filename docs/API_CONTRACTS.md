# API Contracts

Документ фиксирует публичные HTTP- и WebSocket-контракты MVP.

Общее правило:

- `GET /health`, `POST /api/v1/auth/register` и `POST /api/v1/auth/login` доступны без JWT;
- остальные `GET /api/v1/*`, `POST /api/v1/*`, `PATCH /api/v1/*`, `DELETE /api/v1/*` требуют `Authorization: Bearer <token>`.

## Health

### `GET /health`

Проверяет доступность backend и базы данных.

Ответ `200 OK`:

```json
{
  "status": "ok",
  "service": "backend",
  "database": "up"
}
```

Ответ `503 Service Unavailable`:

```json
{
  "status": "degraded",
  "service": "backend",
  "database": "down"
}
```

## Auth

### `POST /api/v1/auth/register`

Создает пользователя и сразу возвращает токен.

Request body:

```json
{
  "email": "user@example.com",
  "name": "Demo User",
  "password": "DemoPass123!"
}
```

Response `200 OK`:

```json
{
  "access_token": "jwt-token",
  "token_type": "bearer",
  "expires_in": 1440,
  "user": {
    "id": 7,
    "email": "user@example.com",
    "name": "Demo User",
    "created_at": "2026-03-29T10:30:00Z",
    "updated_at": "2026-03-29T10:30:00Z"
  }
}
```

### `POST /api/v1/auth/login`

Авторизует пользователя и возвращает токен.

Request body:

```json
{
  "email": "demo@vard.local",
  "password": "DemoPass123!"
}
```

Response `200 OK`: `TokenResponse`

### `GET /api/v1/auth/me`

Возвращает текущего пользователя по JWT.

Response `200 OK`:

```json
{
  "id": 1,
  "email": "demo@vard.local",
  "name": "Demo Owner",
  "created_at": "2026-03-29T10:30:00Z",
  "updated_at": "2026-03-29T10:30:00Z"
}
```

## Projects

### `GET /api/v1/projects`

Возвращает список проектов, доступных текущему пользователю.

Response `200 OK`:

```json
[
  {
    "id": 10,
    "owner_id": 1,
    "name": "Revenue Analytics",
    "description": "Q1 tracking",
    "created_at": "2026-03-29T10:30:00Z",
    "updated_at": "2026-03-29T10:30:00Z"
  }
]
```

### `POST /api/v1/projects`

Создает проект от имени текущего пользователя. Поле `owner_id` не передается в request body и определяется по JWT.

Request body:

```json
{
  "name": "Revenue Analytics",
  "description": "Q1 tracking"
}
```

Response `201 Created`:

```json
{
  "id": 10,
  "owner_id": 1,
  "name": "Revenue Analytics",
  "description": "Q1 tracking",
  "created_at": "2026-03-29T10:30:00Z",
  "updated_at": "2026-03-29T10:30:00Z"
}
```

### `GET /api/v1/projects/{project_id}`

Возвращает один проект.

Response `200 OK`: `ProjectRead`

Response `404 Not Found`:

```json
{
  "detail": "Project not found"
}
```

### `PATCH /api/v1/projects/{project_id}`

Обновляет `name` и/или `description`.

Request body:

```json
{
  "name": "Revenue Analytics v2",
  "description": "Updated description"
}
```

Response `200 OK`: `ProjectRead`

### `DELETE /api/v1/projects/{project_id}`

Удаляет проект.

Response `204 No Content`

## Notebooks

### `GET /api/v1/projects/{project_id}/notebooks`

Возвращает notebook текущего проекта.

Response `200 OK`:

```json
[
  {
    "id": 25,
    "project_id": 10,
    "title": "Exploration",
    "created_at": "2026-03-29T10:40:00Z",
    "updated_at": "2026-03-29T10:40:00Z"
  }
]
```

### `POST /api/v1/projects/{project_id}/notebooks`

Создает notebook в проекте.

Request body:

```json
{
  "title": "Exploration"
}
```

Response `201 Created`: `NotebookRead`

### `GET /api/v1/notebooks/{notebook_id}`

Возвращает notebook по идентификатору.

Response `200 OK`: `NotebookRead`

Response `404 Not Found`:

```json
{
  "detail": "Notebook not found"
}
```

### `PATCH /api/v1/notebooks/{notebook_id}`

Обновляет заголовок notebook.

Request body:

```json
{
  "title": "Exploration Updated"
}
```

Response `200 OK`: `NotebookRead`

### `DELETE /api/v1/notebooks/{notebook_id}`

Удаляет notebook.

Response `204 No Content`

### `GET /api/v1/notebooks/{notebook_id}/export?format=app_json`

Экспортирует notebook в прикладной JSON-формат проекта.

Response `200 OK`:

```json
{
  "format": "collab_ide_notebook",
  "version": "1.0",
  "notebook": {
    "title": "Exploration",
    "metadata": {
      "project_id": 10,
      "source": "collab_ide"
    }
  },
  "cells": [
    {
      "order_index": 0,
      "type": "code",
      "language": "python",
      "source": "print('hello')",
      "output": null,
      "execution_status": "idle"
    }
  ]
}
```

### `POST /api/v1/projects/{project_id}/notebooks/import?format=app_json`

Импортирует notebook из того же прикладного JSON-формата.

Request body: `NotebookAppDocument`

Response `201 Created`:

```json
{
  "format": "app_json",
  "notebook": {
    "id": 33,
    "project_id": 10,
    "title": "Imported Notebook",
    "created_at": "2026-03-29T11:00:00Z",
    "updated_at": "2026-03-29T11:00:00Z"
  },
  "imported_cells": 4
}
```

Примечание:

- `format=ipynb` зарезервирован, но сейчас возвращает `501 Not Implemented`.

## Notebook Members

### `GET /api/v1/notebooks/{notebook_id}/members`

Возвращает список участников notebook.

Response `200 OK`:

```json
[
  {
    "notebook_id": 25,
    "user_id": 1,
    "email": "demo@vard.local",
    "name": "Demo Owner",
    "role": "owner",
    "created_at": "2026-03-29T10:40:00Z"
  }
]
```

### `POST /api/v1/notebooks/{notebook_id}/members/invite`

Добавляет участника по email.

Request body:

```json
{
  "email": "editor@vard.local",
  "role": "editor"
}
```

Response `201 Created`: `NotebookMemberRead`

### `PATCH /api/v1/notebooks/{notebook_id}/members/{target_user_id}`

Меняет роль участника.

Request body:

```json
{
  "role": "viewer"
}
```

Response `200 OK`: `NotebookMemberRead`

## Cells

Перечни значений:

- `type`: `code | markdown`
- `language`: `python | sql | r | markdown`
- `execution_status`: `idle | running | succeeded | failed`

### `GET /api/v1/notebooks/{notebook_id}/cells`

Возвращает ячейки notebook, отсортированные по `order_index ASC`, затем `id ASC`.

Response `200 OK`:

```json
[
  {
    "id": 70,
    "notebook_id": 25,
    "order_index": 0,
    "type": "code",
    "language": "python",
    "source": "print('hello')",
    "output": {
      "output_type": "text",
      "text": {
        "stdout": "hello\n",
        "stderr": "",
        "result": null
      },
      "table": null,
      "error": null
    },
    "execution_status": "succeeded",
    "created_at": "2026-03-29T10:45:00Z",
    "updated_at": "2026-03-29T10:45:00Z"
  }
]
```

Примечание:

- `CellRead.output` всегда сериализуется как структурированный объект `CellOutput | null`.
- Для совместимости старые plain-text значения внутри БД нормализуются backend-ом в `output_type: "text"`.

### `POST /api/v1/notebooks/{notebook_id}/cells`

Создает ячейку.

Request body:

```json
{
  "order_index": 0,
  "type": "code",
  "language": "python",
  "source": "print('hello')",
  "output": null,
  "execution_status": "idle"
}
```

Response `201 Created`: `CellRead`

### `GET /api/v1/cells/{cell_id}`

Возвращает одну ячейку.

Response `200 OK`: `CellRead`

Response `404 Not Found`:

```json
{
  "detail": "Cell not found"
}
```

### `PATCH /api/v1/cells/{cell_id}`

Обновляет поля ячейки.

Request body:

```json
{
  "order_index": 1,
  "source": "SELECT * FROM users",
  "language": "sql"
}
```

Response `200 OK`: `CellRead`

### `DELETE /api/v1/cells/{cell_id}`

Удаляет ячейку.

Response `204 No Content`

### `POST /api/v1/cells/{cell_id}/execute`

Запускает ячейку в ее сохраненном языке. Поле `source` в request body необязательно: если оно не передано, используется сохраненное содержимое ячейки.

Request body:

```json
{
  "source": "print('hello world')"
}
```

Response `200 OK` для текстового результата:

```json
{
  "status": "succeeded",
  "language": "python",
  "output_type": "text",
  "output": {
    "stdout": "hello world\n",
    "stderr": "",
    "result": null
  },
  "error": null
}
```

Response `200 OK` для табличного результата:

```json
{
  "status": "succeeded",
  "language": "sql",
  "output_type": "table",
  "output": {
    "columns": ["id", "name"],
    "rows": [[1, "Ada"]],
    "row_count": 1
  },
  "error": null
}
```

## Schema и CSV Import

### `GET /api/v1/schema`

Возвращает снимок текущей схемы БД для SQL-подсказок и sidebar браузера схемы.

Response `200 OK`:

```json
{
  "dialect": "postgresql",
  "tables": [
    {
      "schema": "public",
      "name": "projects",
      "description": "Project metadata table",
      "columns": [
        { "name": "id", "data_type": "integer" },
        { "name": "name", "data_type": "character varying" }
      ]
    }
  ]
}
```

### `POST /api/v1/schema/import-csv`

Импортирует CSV-файл в PostgreSQL как пользовательскую таблицу.

Формат запроса:

- `multipart/form-data`
- поле `file`: CSV-файл
- поле `table_name`: необязательное имя таблицы

Response `201 Created`:

```json
{
  "schema": "public",
  "table_name": "user_7_sales_data",
  "columns": ["id", "amount", "region"],
  "imported_rows": 120,
  "description": "Table 'user_7_sales_data' imported from 'sales.csv' (rows: 120)."
}
```

Response `400 Bad Request`:

```json
{
  "detail": "CSV file is empty"
}
```

### `GET /api/v1/schema/csv-imports`

Возвращает список CSV-таблиц, импортированных текущим пользователем.

Response `200 OK`:

```json
{
  "imports": [
    {
      "schema": "public",
      "table_name": "user_7_sales_data",
      "source_file": "sales.csv",
      "imported_rows": 120,
      "columns": ["id", "amount", "region"],
      "imported_at": "2026-03-29T10:30:00+00:00",
      "description": "Table 'user_7_sales_data' imported from 'sales.csv' (rows: 120)."
    }
  ]
}
```

### `DELETE /api/v1/schema/csv-imports/{table_name}`

Удаляет пользовательскую CSV-таблицу.

Response `204 No Content`

## AI

AI-контур специально сделан линейным и явным:

`request DTO -> проверка доступа по cell_id -> optional SQL schema enrichment -> PromptBuilder -> OllamaAIService -> normalized DTO`

### `POST /api/v1/ai/suggest`

Возвращает один текстовый ответ AI для выбранной ячейки.

Особенности запроса:

- `cell_id` обязателен и используется для проверки доступа;
- `notebook_context` передается клиентом явно;
- backend не достраивает `notebook_context` скрыто;
- `schema_context` можно передать явно, иначе для SQL backend при необходимости добавит снимок схемы сам;
- `chat_history` содержит только пользовательские и assistant-сообщения панели.

Request body:

```json
{
  "cell_id": 70,
  "language": "sql",
  "source": "SELECT id, name FROM users",
  "user_prompt": "Предложи улучшение запроса",
  "response_language": "ru",
  "notebook_context": [
    {
      "cell_id": 69,
      "order_index": 0,
      "type": "markdown",
      "language": "markdown",
      "source": "Нужны только активные пользователи"
    }
  ],
  "schema_context": {
    "dialect": "postgresql",
    "tables": [
      {
        "name": "public.users",
        "columns": [
          { "name": "id", "data_type": "integer" },
          { "name": "name", "data_type": "character varying" },
          { "name": "is_active", "data_type": "boolean" }
        ]
      }
    ]
  },
  "chat_history": [
    { "role": "user", "text": "Сделай короче" },
    { "role": "assistant", "text": "Можно убрать лишний CTE." }
  ]
}
```

Response `200 OK`:

```json
{
  "response": "Добавьте фильтр по is_active и LIMIT 100 для демо-запроса."
}
```

Основные ошибки:

- `404 Not Found`: ячейка не найдена или недоступна;
- `503 Service Unavailable`: Ollama недоступен, ответ пустой или пришел в некорректном формате.

### `POST /api/v1/ai/autocomplete`

Возвращает одну inline-вставку для Monaco или `null`.

Request body:

```json
{
  "cell_id": 70,
  "language": "python",
  "source": "import ",
  "cursor_offset": 7,
  "notebook_context": [],
  "schema_context": null
}
```

Response `200 OK`:

```json
{
  "provider": "ollama",
  "model": "qwen2.5-coder:1.5b",
  "suggestion": {
    "label": "AI completion",
    "insert_text": "pandas as pd",
    "detail": null
  }
}
```

Если полезной вставки нет:

```json
{
  "provider": "ollama",
  "model": "qwen2.5-coder:1.5b",
  "suggestion": null
}
```

### `GET /api/v1/ai/health`

Показывает состояние AI-провайдера без выполнения `suggest` или `autocomplete`.

Response `200 OK`:

```json
{
  "status": "ok",
  "provider": "ollama",
  "configured_model": "qwen2.5-coder:1.5b",
  "fallback_mode": "disabled",
  "ollama": {
    "checked": true,
    "available": true,
    "detail": "Ollama model 'qwen2.5-coder:1.5b' is available.",
    "base_url": "http://localhost:11434",
    "configured_model": "qwen2.5-coder:1.5b"
  }
}
```

Примечание:

- поле `fallback_mode` сохранено в ответе, но в текущем MVP всегда равно `"disabled"`, потому что fallback provider не используется.

## WebSocket

### `WS /ws/notebooks/{notebook_id}?client_id={uuid}&token={jwt}`

Канал синхронизации метаданных notebook.

Client -> server:

```json
{
  "type": "cell_event",
  "event": "update_cell",
  "payload": {
    "cell_id": 70,
    "fields": ["order_index"]
  }
}
```

Server join ack:

```json
{
  "type": "join_ack",
  "notebook_id": 25,
  "client_id": "1e8d9f2c-1f38-41c1-b64f-b8f2f92dd8a4",
  "server_ts": "2026-03-29T12:45:10.123456+00:00"
}
```

Server event fanout:

```json
{
  "type": "cell_event",
  "notebook_id": 25,
  "event": "reorder_cells",
  "payload": {
    "updates": [
      { "cell_id": 70, "order_index": 1 },
      { "cell_id": 71, "order_index": 0 }
    ]
  },
  "source_client_id": "1e8d9f2c-1f38-41c1-b64f-b8f2f92dd8a4",
  "server_ts": "2026-03-29T12:45:11.555000+00:00"
}
```

Ошибки доступа закрывают соединение кодами `4401`, `4403` или `4404`.

### `WS /ws/yjs/notebook-{notebook_id}?token={jwt}`

Yjs-канал для совместного редактирования `cell.source`.

Особенности:

- room id фиксирован как `notebook-{notebook_id}`;
- сервер проверяет JWT и права на редактирование до подключения;
- формат кадров соответствует `y-websocket` protocol.
