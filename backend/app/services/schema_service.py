import csv
import json
import re
from datetime import datetime, UTC
from io import StringIO
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.schemas.schema import (
    CSVImportItem,
    CSVImportListResponse,
    CSVImportResponse,
    DatabaseColumnSchema,
    DatabaseSchemaResponse,
    DatabaseTableSchema,
)

MAX_IMPORTED_ROWS = 20_000
MAX_IMPORTED_COLUMNS = 120
MAX_IMPORTED_FILE_BYTES = 5 * 1024 * 1024
MAX_IDENTIFIER_LENGTH = 55
IDENTIFIER_PATTERN = re.compile(r"^[a-z_][a-z0-9_]{0,54}$")
CSV_COMMENT_TYPE = "csv_import"


class SchemaServiceError(ValueError):
    """Пользовательская ошибка сценариев schema/csv import."""


class SchemaService:
    """Сервис чтения схемы БД и импорта CSV в таблицы MVP."""

    def __init__(self) -> None:
        self.csv_import_storage_dir = Path(settings.csv_import_storage_dir)

    async def get_database_schema(self, db: AsyncSession) -> DatabaseSchemaResponse:
        """Возвращает упрощенное описание пользовательских таблиц БД."""
        query = text(
            """
            SELECT
                c.table_schema,
                c.table_name,
                c.column_name,
                c.data_type
            FROM information_schema.columns AS c
            WHERE c.table_schema NOT IN ('pg_catalog', 'information_schema')
            ORDER BY c.table_schema, c.table_name, c.ordinal_position
            """
        )

        result = await db.execute(query)
        rows = result.mappings().all()
        descriptions_map = await self._load_table_descriptions(db)

        tables_map: dict[tuple[str, str], DatabaseTableSchema] = {}
        for row in rows:
            schema_name = str(row["table_schema"])
            table_name = str(row["table_name"])
            key = (schema_name, table_name)

            table = tables_map.get(key)
            if table is None:
                # Columns are received row-by-row, so table objects are assembled incrementally.
                table = DatabaseTableSchema(
                    schema_name=schema_name,
                    name=table_name,
                    columns=[],
                    description=self._extract_table_description(descriptions_map.get(key)),
                )
                tables_map[key] = table

            table.columns.append(
                DatabaseColumnSchema(
                    name=str(row["column_name"]),
                    data_type=str(row["data_type"]),
                )
            )

        return DatabaseSchemaResponse(tables=list(tables_map.values()))

    async def import_csv(
        self,
        db: AsyncSession,
        *,
        file_bytes: bytes,
        file_name: str | None,
        table_name: str | None,
        user_id: int,
    ) -> CSVImportResponse:
        """Импортирует CSV в таблицу `public` и сохраняет служебный snapshot."""
        if not file_bytes:
            raise SchemaServiceError("CSV file is empty.")
        if len(file_bytes) > MAX_IMPORTED_FILE_BYTES:
            raise SchemaServiceError("CSV file is too large (max 5 MB).")

        csv_text = self._decode_csv_bytes(file_bytes)
        reader = csv.reader(StringIO(csv_text))
        rows = list(reader)
        if not rows:
            raise SchemaServiceError("CSV file has no rows.")

        header = rows[0]
        if len(header) == 0:
            raise SchemaServiceError("CSV header is missing.")
        if len(header) > MAX_IMPORTED_COLUMNS:
            raise SchemaServiceError(f"CSV has too many columns (max {MAX_IMPORTED_COLUMNS}).")

        normalized_columns = self._normalize_column_names(header)
        data_rows = rows[1:]
        if len(data_rows) > MAX_IMPORTED_ROWS:
            raise SchemaServiceError(f"CSV has too many rows (max {MAX_IMPORTED_ROWS}).")

        base_table_name = table_name
        if base_table_name is None or not base_table_name.strip():
            source_name = Path(file_name or "dataset").stem
            base_table_name = f"user_{user_id}_{source_name}"
        normalized_table_name = self._normalize_identifier(base_table_name, default_prefix="table")

        if table_name and await self._table_exists(db, normalized_table_name):
            raise SchemaServiceError(f"Table '{normalized_table_name}' already exists.")

        if not table_name:
            normalized_table_name = await self._generate_unique_table_name(db, normalized_table_name)

        await db.execute(text(self._build_create_table_sql(normalized_table_name, normalized_columns)))

        imported_rows = 0
        if data_rows:
            payload_rows = [self._build_row_payload(row, normalized_columns) for row in data_rows]
            await db.execute(text(self._build_insert_sql(normalized_table_name, normalized_columns)), payload_rows)
            imported_rows = len(payload_rows)

        normalized_data_rows = [self._build_row_values(row, normalized_columns) for row in data_rows]

        table_description = self._build_csv_table_description(
            table_name=normalized_table_name,
            file_name=file_name,
            imported_rows=imported_rows,
        )
        comment_payload = {
            "type": CSV_COMMENT_TYPE,
            "owner_id": user_id,
            "source_file": file_name,
            "imported_rows": imported_rows,
            "columns": normalized_columns,
            "imported_at": datetime.now(UTC).isoformat(),
            "description": table_description,
        }
        comment_literal = self._escape_sql_string_literal(json.dumps(comment_payload, ensure_ascii=False))
        await db.execute(text(f'COMMENT ON TABLE "public"."{normalized_table_name}" IS \'{comment_literal}\''))
        self._write_csv_snapshot(
            user_id=user_id,
            table_name=normalized_table_name,
            columns=normalized_columns,
            rows=normalized_data_rows,
        )

        await db.commit()

        return CSVImportResponse(
            schema_name="public",
            table_name=normalized_table_name,
            columns=normalized_columns,
            imported_rows=imported_rows,
            description=table_description,
        )

    async def list_csv_imports(self, db: AsyncSession, *, user_id: int) -> CSVImportListResponse:
        """Возвращает CSV-таблицы, импортированные текущим пользователем."""
        descriptions_map = await self._load_table_descriptions(db)
        items: list[CSVImportItem] = []
        for (schema_name, table_name), raw_description in descriptions_map.items():
            payload = self._parse_csv_comment(raw_description)
            if payload is None:
                continue
            if int(payload.get("owner_id", -1)) != user_id:
                continue

            items.append(
                CSVImportItem(
                    schema_name=schema_name,
                    table_name=table_name,
                    source_file=payload.get("source_file"),
                    imported_rows=int(payload.get("imported_rows", 0)),
                    columns=list(payload.get("columns", [])),
                    imported_at=payload.get("imported_at"),
                    description=payload.get("description"),
                )
            )

        items.sort(key=lambda item: (item.imported_at or "", item.table_name), reverse=True)
        return CSVImportListResponse(imports=items)

    async def delete_csv_import(self, db: AsyncSession, *, table_name: str, user_id: int) -> None:
        """Удаляет CSV-таблицу пользователя и локальный snapshot."""
        normalized_table_name = self._normalize_identifier(table_name, default_prefix="table")
        if not IDENTIFIER_PATTERN.match(normalized_table_name):
            raise SchemaServiceError("Invalid table name.")

        descriptions_map = await self._load_table_descriptions(db)
        raw_description = descriptions_map.get(("public", normalized_table_name))
        if raw_description is None:
            raise SchemaServiceError(f"Imported table '{normalized_table_name}' was not found.")

        payload = self._parse_csv_comment(raw_description)
        if payload is None:
            raise SchemaServiceError(f"Table '{normalized_table_name}' is not a managed CSV import.")
        if int(payload.get("owner_id", -1)) != user_id:
            raise SchemaServiceError("You can delete only your own imported tables.")

        await db.execute(text(f'DROP TABLE "public"."{normalized_table_name}"'))
        await db.commit()
        self._delete_csv_snapshot(user_id=user_id, table_name=normalized_table_name)

    def _decode_csv_bytes(self, raw_bytes: bytes) -> str:
        for encoding in ("utf-8-sig", "utf-8", "cp1251", "latin-1"):
            try:
                return raw_bytes.decode(encoding)
            except UnicodeDecodeError:
                continue
        raise SchemaServiceError("CSV encoding is not supported. Use UTF-8.")

    def _normalize_column_names(self, columns: list[str]) -> list[str]:
        seen: set[str] = set()
        normalized: list[str] = []
        for index, original in enumerate(columns, start=1):
            base = self._normalize_identifier(original, default_prefix=f"column_{index}")
            candidate = base
            suffix = 2
            while candidate in seen:
                candidate = f"{base}_{suffix}"
                suffix += 1
            seen.add(candidate)
            normalized.append(candidate)
        return normalized

    def _normalize_identifier(self, value: str, *, default_prefix: str) -> str:
        candidate = re.sub(r"[^a-zA-Z0-9_]+", "_", value.strip().lower())
        candidate = re.sub(r"_+", "_", candidate).strip("_")
        if not candidate:
            candidate = default_prefix
        if candidate[0].isdigit():
            candidate = f"{default_prefix}_{candidate}"
        return candidate[:MAX_IDENTIFIER_LENGTH]

    async def _table_exists(self, db: AsyncSession, table_name: str) -> bool:
        result = await db.execute(
            text(
                """
                SELECT 1
                FROM information_schema.tables
                WHERE table_schema = 'public' AND table_name = :table_name
                LIMIT 1
                """
            ),
            {"table_name": table_name},
        )
        return result.scalar_one_or_none() is not None

    async def _generate_unique_table_name(self, db: AsyncSession, base_name: str) -> str:
        if not await self._table_exists(db, base_name):
            return base_name

        for suffix in range(2, 200):
            candidate = f"{base_name}_{suffix}"
            if len(candidate) > MAX_IDENTIFIER_LENGTH:
                candidate = candidate[:MAX_IDENTIFIER_LENGTH]
            if not await self._table_exists(db, candidate):
                return candidate

        raise SchemaServiceError("Could not generate a unique table name for CSV import.")

    def _build_create_table_sql(self, table_name: str, columns: list[str]) -> str:
        column_sql = ", ".join(f"\"{column}\" TEXT" for column in columns)
        return f"CREATE TABLE \"public\".\"{table_name}\" ({column_sql})"

    def _build_insert_sql(self, table_name: str, columns: list[str]) -> str:
        quoted_columns = ", ".join(f"\"{column}\"" for column in columns)
        placeholders = ", ".join(f":{column}" for column in columns)
        return f"INSERT INTO \"public\".\"{table_name}\" ({quoted_columns}) VALUES ({placeholders})"

    def _build_row_payload(self, row: list[str], columns: list[str]) -> dict[str, str]:
        normalized_values = self._build_row_values(row, columns)
        return {columns[index]: normalized_values[index] for index in range(len(columns))}

    def _build_row_values(self, row: list[str], columns: list[str]) -> list[str]:
        return row[: len(columns)] + [""] * max(0, len(columns) - len(row))

    def _build_csv_table_description(self, *, table_name: str, file_name: str | None, imported_rows: int) -> str:
        source = file_name or "uploaded.csv"
        return f"Table '{table_name}' imported from '{source}' (rows: {imported_rows})."

    def _escape_sql_string_literal(self, value: str) -> str:
        return value.replace("'", "''")

    def _write_csv_snapshot(self, *, user_id: int, table_name: str, columns: list[str], rows: list[list[str]]) -> None:
        target_dir = self.csv_import_storage_dir / str(user_id)
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / f"{table_name}.csv"
        with target_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(columns)
            writer.writerows(rows)

    def _delete_csv_snapshot(self, *, user_id: int, table_name: str) -> None:
        target_path = self.csv_import_storage_dir / str(user_id) / f"{table_name}.csv"
        try:
            target_path.unlink(missing_ok=True)
        except OSError:
            return

    async def _load_table_descriptions(self, db: AsyncSession) -> dict[tuple[str, str], str]:
        result = await db.execute(
            text(
                """
                SELECT
                    n.nspname AS table_schema,
                    c.relname AS table_name,
                    obj_description(c.oid, 'pg_class') AS table_description
                FROM pg_class c
                INNER JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE c.relkind = 'r'
                  AND n.nspname NOT IN ('pg_catalog', 'information_schema')
                """
            )
        )
        rows = result.mappings().all()
        mapping: dict[tuple[str, str], str] = {}
        for row in rows:
            description = row.get("table_description")
            if not isinstance(description, str) or not description.strip():
                continue
            mapping[(str(row["table_schema"]), str(row["table_name"]))] = description
        return mapping

    def _extract_table_description(self, raw_description: str | None) -> str | None:
        if raw_description is None:
            return None
        payload = self._parse_csv_comment(raw_description)
        if payload is None:
            return raw_description
        description = payload.get("description")
        return description if isinstance(description, str) else raw_description

    def _parse_csv_comment(self, raw_description: str | None) -> dict[str, object] | None:
        if raw_description is None:
            return None
        try:
            payload = json.loads(raw_description)
        except json.JSONDecodeError:
            return None
        if not isinstance(payload, dict):
            return None
        if payload.get("type") != CSV_COMMENT_TYPE:
            return None
        return payload
