import ast
import builtins
import csv
import contextlib
import io
import json
import re
import sys
import traceback
from pathlib import Path
from typing import Any

ALLOWED_IMPORT_MODULES = {
    "collections",
    "datetime",
    "functools",
    "itertools",
    "json",
    "math",
    "random",
    "statistics",
}

DISALLOWED_CALL_NAMES = {"open", "exec", "eval", "compile", "input", "__import__", "breakpoint"}
MAX_OUTPUT_CHARS = 20_000
IDENTIFIER_PATTERN = re.compile(r"^[a-z_][a-z0-9_]{0,54}$")

SAFE_BUILTIN_NAMES = {
    "abs",
    "all",
    "any",
    "bool",
    "dict",
    "enumerate",
    "filter",
    "float",
    "int",
    "len",
    "list",
    "map",
    "max",
    "min",
    "print",
    "range",
    "repr",
    "reversed",
    "round",
    "set",
    "sorted",
    "str",
    "sum",
    "tuple",
    "zip",
    "Exception",
    "TypeError",
    "ValueError",
}


def _restricted_import(name: str, globals_: dict[str, Any] | None = None, locals_: dict[str, Any] | None = None, fromlist: tuple[Any, ...] = (), level: int = 0) -> Any:
    root_module = name.split(".")[0]
    if level != 0:
        raise ImportError("Relative imports are not allowed in sandbox mode.")
    if root_module not in ALLOWED_IMPORT_MODULES:
        raise ImportError(f"Import '{root_module}' is not allowed in sandbox mode.")
    return builtins.__import__(name, globals_, locals_, fromlist, level)


def _build_safe_builtins() -> dict[str, Any]:
    safe: dict[str, Any] = {name: getattr(builtins, name) for name in SAFE_BUILTIN_NAMES}
    safe["__import__"] = _restricted_import
    return safe


class SafetyValidator(ast.NodeVisitor):
    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            module_name = alias.name.split(".")[0]
            if module_name not in ALLOWED_IMPORT_MODULES:
                raise ValueError(f"Import '{module_name}' is not allowed in sandbox mode.")
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        module_name = (node.module or "").split(".")[0]
        if node.level != 0:
            raise ValueError("Relative imports are not allowed in sandbox mode.")
        if module_name not in ALLOWED_IMPORT_MODULES:
            raise ValueError(f"Import '{module_name}' is not allowed in sandbox mode.")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Name) and node.func.id in DISALLOWED_CALL_NAMES:
            raise ValueError(f"Call '{node.func.id}' is blocked in sandbox mode.")
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr.startswith("__"):
            raise ValueError("Dunder attribute access is blocked in sandbox mode.")
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if node.id.startswith("__"):
            raise ValueError("Dunder names are blocked in sandbox mode.")
        self.generic_visit(node)


def _truncate(value: str) -> str:
    if len(value) <= MAX_OUTPUT_CHARS:
        return value
    return f"{value[:MAX_OUTPUT_CHARS]}\n... output truncated ..."


def _compile_source(tree: ast.Module) -> tuple[Any, Any | None]:
    # Notebook UX: if the last statement is an expression, return its repr as "result".
    if tree.body and isinstance(tree.body[-1], ast.Expr):
        exec_tree = ast.Module(body=tree.body[:-1], type_ignores=[])
        eval_tree = ast.Expression(body=tree.body[-1].value)
        exec_code = compile(exec_tree, filename="<cell>", mode="exec")
        eval_code = compile(eval_tree, filename="<cell>", mode="eval")
        return exec_code, eval_code

    exec_code = compile(tree, filename="<cell>", mode="exec")
    return exec_code, None


def _normalize_table_name(value: str) -> str:
    candidate = re.sub(r"[^a-zA-Z0-9_]+", "_", value.strip().lower())
    candidate = re.sub(r"_+", "_", candidate).strip("_")
    if not candidate:
        raise ValueError("Table name is required.")
    if candidate[0].isdigit():
        candidate = f"table_{candidate}"
    candidate = candidate[:55]
    if not IDENTIFIER_PATTERN.match(candidate):
        raise ValueError("Invalid table name.")
    return candidate


def _build_csv_helpers(csv_import_storage_dir: str | None, user_id: int | None) -> tuple[Any, Any]:
    if not csv_import_storage_dir or user_id is None:
        base_dir = None
    else:
        base_dir = Path(csv_import_storage_dir) / str(user_id)

    def list_csv_imports() -> list[str]:
        if base_dir is None or not base_dir.exists():
            return []
        return sorted(path.stem for path in base_dir.glob("*.csv") if path.is_file())

    def load_csv_import(table_name: str, max_rows: int | None = None) -> list[dict[str, str]]:
        if base_dir is None:
            raise ValueError("CSV import storage is not configured.")

        normalized_name = _normalize_table_name(table_name)
        csv_path = base_dir / f"{normalized_name}.csv"
        if not csv_path.exists():
            raise ValueError(f"CSV import '{normalized_name}' not found for current user.")

        limit = None
        if max_rows is not None:
            limit = int(max_rows)
            if limit < 1:
                raise ValueError("max_rows must be >= 1.")

        rows: list[dict[str, str]] = []
        with csv_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for index, row in enumerate(reader, start=1):
                rows.append({str(key): "" if value is None else str(value) for key, value in row.items()})
                if limit is not None and index >= limit:
                    break
        return rows

    return list_csv_imports, load_csv_import


def _render_exception(error: BaseException) -> str:
    if isinstance(error, (ImportError, ValueError, TypeError)):
        return str(error)
    return traceback.format_exc()


def execute_python(source: str, *, user_id: int | None = None, csv_import_storage_dir: str | None = None) -> dict[str, Any]:
    stdout_buffer = io.StringIO()
    stderr_buffer = io.StringIO()
    result: str | None = None
    status = "succeeded"

    try:
        tree = ast.parse(source, mode="exec")
        # Static AST checks block known dangerous constructs before execution.
        SafetyValidator().visit(tree)
        exec_code, eval_code = _compile_source(tree)

        list_csv_imports, load_csv_import = _build_csv_helpers(csv_import_storage_dir, user_id)
        scope: dict[str, Any] = {
            "__builtins__": _build_safe_builtins(),
            "list_csv_imports": list_csv_imports,
            "load_csv_import": load_csv_import,
        }
        with contextlib.redirect_stdout(stdout_buffer), contextlib.redirect_stderr(stderr_buffer):
            exec(exec_code, scope, scope)
            if eval_code is not None:
                final_value = eval(eval_code, scope, scope)
                if final_value is not None:
                    result = repr(final_value)
    except Exception as error:  # noqa: BLE001 - worker must always return structured response.
        status = "failed"
        stderr_buffer.write(_render_exception(error))

    return {
        "stdout": _truncate(stdout_buffer.getvalue()),
        "stderr": _truncate(stderr_buffer.getvalue()),
        "result": result,
        "status": status,
    }


def _safe_payload(raw_payload: bytes) -> dict[str, Any]:
    if not raw_payload:
        return {"source": ""}
    payload = json.loads(raw_payload.decode("utf-8"))
    if not isinstance(payload, dict):
        raise TypeError("Execution payload must be a JSON object.")
    return payload


def _build_error_response(error: BaseException) -> dict[str, Any]:
    return {
        "stdout": "",
        "stderr": _truncate(_render_exception(error)),
        "result": None,
        "status": "failed",
    }


def main() -> None:
    response: dict[str, Any]
    try:
        payload = _safe_payload(sys.stdin.buffer.read())
        source = payload.get("source", "")
        if not isinstance(source, str):
            raise TypeError("'source' must be a string.")
        raw_user_id = payload.get("user_id")
        user_id = int(raw_user_id) if raw_user_id is not None else None
        raw_storage_dir = payload.get("csv_import_storage_dir")
        storage_dir = str(raw_storage_dir) if isinstance(raw_storage_dir, str) else None
        response = execute_python(source, user_id=user_id, csv_import_storage_dir=storage_dir)
    except Exception as error:  # noqa: BLE001 - worker must never crash caller process.
        response = _build_error_response(error)

    sys.stdout.write(json.dumps(response))


if __name__ == "__main__":
    main()
