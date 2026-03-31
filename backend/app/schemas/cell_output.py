import json
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.execution import TableExecutionOutput, TextExecutionOutput


class CellOutput(BaseModel):
    output_type: Literal["text", "table"]
    text: TextExecutionOutput | None = None
    table: TableExecutionOutput | None = None
    error: str | None = None


def serialize_cell_output(output: CellOutput | dict[str, Any] | None) -> str | None:
    if output is None:
        return None
    if isinstance(output, dict):
        return CellOutput.model_validate(output).model_dump_json()
    return output.model_dump_json()


def parse_cell_output(raw_output: str | None) -> CellOutput | None:
    if raw_output is None:
        return None

    stripped = raw_output.strip()
    if not stripped:
        return None

    try:
        payload = json.loads(stripped)
    except json.JSONDecodeError:
        # Legacy plain-text outputs are normalized as text outputs for UI compatibility.
        return CellOutput(
            output_type="text",
            text=TextExecutionOutput(stdout=raw_output, stderr="", result=None),
            error=None,
        )

    if not isinstance(payload, dict):
        return CellOutput(
            output_type="text",
            text=TextExecutionOutput(stdout=str(payload), stderr="", result=None),
            error=None,
        )

    output_type = payload.get("output_type")
    if output_type == "text":
        text_payload = payload.get("text")
        parsed_text = (
            TextExecutionOutput.model_validate(text_payload)
            if isinstance(text_payload, dict)
            else TextExecutionOutput(
                stdout=str(payload.get("stdout", "")),
                stderr=str(payload.get("stderr", "")),
                result=_coerce_optional_string(payload.get("result")),
            )
        )
        return CellOutput(
            output_type="text",
            text=parsed_text,
            table=None,
            error=_coerce_optional_string(payload.get("error")),
        )

    if output_type in {"table", "sql"}:
        table_payload = payload.get("table")
        parsed_table = (
            TableExecutionOutput.model_validate(table_payload)
            if isinstance(table_payload, dict)
            else TableExecutionOutput(
                columns=_coerce_string_list(payload.get("columns")),
                rows=_coerce_rows(payload.get("rows")),
                row_count=_coerce_row_count(payload.get("row_count"), payload.get("rows")),
            )
        )
        return CellOutput(
            output_type="table",
            text=None,
            table=parsed_table,
            error=_coerce_optional_string(payload.get("error")),
        )

    # Fallback for partially structured legacy payloads.
    if "columns" in payload and "rows" in payload:
        parsed_table = TableExecutionOutput(
            columns=_coerce_string_list(payload.get("columns")),
            rows=_coerce_rows(payload.get("rows")),
            row_count=_coerce_row_count(payload.get("row_count"), payload.get("rows")),
        )
        return CellOutput(
            output_type="table",
            text=None,
            table=parsed_table,
            error=_coerce_optional_string(payload.get("error")),
        )

    return CellOutput(
        output_type="text",
        text=TextExecutionOutput(
            stdout=str(payload.get("stdout", raw_output)),
            stderr=str(payload.get("stderr", "")),
            result=_coerce_optional_string(payload.get("result")),
        ),
        table=None,
        error=_coerce_optional_string(payload.get("error")),
    )


def _coerce_optional_string(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


def _coerce_string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value]


def _coerce_rows(value: Any) -> list[list[str | int | float | bool | None]]:
    if not isinstance(value, list):
        return []

    rows: list[list[str | int | float | bool | None]] = []
    for row in value:
        if not isinstance(row, list):
            continue
        rows.append([_coerce_cell_value(item) for item in row])
    return rows


def _coerce_cell_value(value: Any) -> str | int | float | bool | None:
    if value is None:
        return None
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _coerce_row_count(row_count: Any, rows: Any) -> int:
    if isinstance(row_count, int):
        return row_count
    if isinstance(rows, list):
        return len(rows)
    return 0
