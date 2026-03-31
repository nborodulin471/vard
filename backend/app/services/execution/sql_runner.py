import re
from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import CellExecutionStatus
from app.schemas.execution import SQLCellValue
from app.services.execution.base import TableExecutionResult

DESTRUCTIVE_SQL_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "ALTER",
    "DROP",
    "TRUNCATE",
    "CREATE",
    "GRANT",
    "REVOKE",
    "COPY",
    "MERGE",
    "CALL",
    "DO",
    "VACUUM",
    "COMMENT",
    "REFRESH",
    "CLUSTER",
    "REINDEX",
    "LOCK",
}

# MVP hard limit to keep response payload bounded.
MAX_SQL_ROWS = 200


class SQLValidationError(ValueError):
    pass


class SQLQueryValidator:
    def validate_select_only(self, source: str) -> str:
        query = source.strip()
        if not query:
            raise SQLValidationError("SQL source is empty.")

        sanitized = self._strip_comments_and_literals(query)
        sanitized = sanitized.strip()

        if ";" in sanitized[:-1] or (sanitized.endswith(";") and ";" in sanitized[:-1]):
            raise SQLValidationError("Only a single SQL statement is allowed.")

        query_without_semicolon = query[:-1].strip() if query.endswith(";") else query
        sanitized_without_semicolon = sanitized[:-1].strip() if sanitized.endswith(";") else sanitized
        upper_sql = sanitized_without_semicolon.upper()

        if not upper_sql.startswith("SELECT") and not upper_sql.startswith("WITH"):
            raise SQLValidationError("Only SELECT queries are allowed in MVP execution.")

        for keyword in DESTRUCTIVE_SQL_KEYWORDS:
            if re.search(rf"\b{keyword}\b", upper_sql):
                raise SQLValidationError(f"SQL keyword '{keyword}' is not allowed in MVP execution.")

        # Prevent simple DoS patterns in MVP mode.
        if re.search(r"\bPG_SLEEP\s*\(", upper_sql):
            raise SQLValidationError("Function 'pg_sleep' is not allowed in MVP execution.")

        return query_without_semicolon

    def _strip_comments_and_literals(self, source: str) -> str:
        output: list[str] = []
        index = 0
        in_single_quote = False
        in_double_quote = False
        in_line_comment = False
        in_block_comment = False

        while index < len(source):
            char = source[index]
            next_char = source[index + 1] if index + 1 < len(source) else ""

            if in_line_comment:
                if char == "\n":
                    in_line_comment = False
                    output.append(char)
                else:
                    output.append(" ")
                index += 1
                continue

            if in_block_comment:
                if char == "*" and next_char == "/":
                    in_block_comment = False
                    output.extend([" ", " "])
                    index += 2
                else:
                    output.append(" ")
                    index += 1
                continue

            if in_single_quote:
                if char == "'" and next_char == "'":
                    output.extend([" ", " "])
                    index += 2
                    continue
                output.append(" ")
                if char == "'":
                    in_single_quote = False
                index += 1
                continue

            if in_double_quote:
                output.append(" ")
                if char == '"':
                    in_double_quote = False
                index += 1
                continue

            if char == "-" and next_char == "-":
                in_line_comment = True
                output.extend([" ", " "])
                index += 2
                continue

            if char == "/" and next_char == "*":
                in_block_comment = True
                output.extend([" ", " "])
                index += 2
                continue

            if char == "'":
                in_single_quote = True
                output.append(" ")
                index += 1
                continue

            if char == '"':
                in_double_quote = True
                output.append(" ")
                index += 1
                continue

            output.append(char)
            index += 1

        return "".join(output)


class SQLRunner:
    def __init__(self, validator: SQLQueryValidator | None = None, max_rows: int = MAX_SQL_ROWS) -> None:
        self.validator = validator or SQLQueryValidator()
        self.max_rows = max_rows

    async def execute(self, db: AsyncSession, source: str) -> TableExecutionResult:
        try:
            safe_query = self.validator.validate_select_only(source)
        except SQLValidationError as error:
            return TableExecutionResult(
                columns=[],
                rows=[],
                row_count=0,
                status=CellExecutionStatus.FAILED,
                error=str(error),
            )

        try:
            query_result = await db.execute(text(safe_query))
        except SQLAlchemyError as error:
            return TableExecutionResult(
                columns=[],
                rows=[],
                row_count=0,
                status=CellExecutionStatus.FAILED,
                error=self._normalize_error(str(error)),
            )

        columns = [str(column) for column in query_result.keys()]
        raw_rows = query_result.mappings().fetchmany(self.max_rows)

        rows: list[list[SQLCellValue]] = []
        for row in raw_rows:
            rows.append([self._serialize_value(row.get(column)) for column in columns])

        return TableExecutionResult(
            columns=columns,
            rows=rows,
            row_count=len(rows),
            status=CellExecutionStatus.SUCCEEDED,
            error=None,
        )

    def _serialize_value(self, value: object) -> SQLCellValue:
        if value is None:
            return None
        if isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, Decimal):
            return str(value)
        if isinstance(value, (datetime, date, time)):
            return value.isoformat()
        if isinstance(value, UUID):
            return str(value)
        if isinstance(value, bytes):
            return value.hex()
        return str(value)

    def _normalize_error(self, raw_error: str) -> str:
        first_line = raw_error.strip().splitlines()[0] if raw_error.strip() else "SQL execution failed."
        return first_line[:500]
