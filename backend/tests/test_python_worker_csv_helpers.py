from __future__ import annotations

import csv
from pathlib import Path

from app.services.execution.python_worker import execute_python


def test_python_worker_can_read_imported_csv(tmp_path: Path) -> None:
    user_dir = tmp_path / "77"
    user_dir.mkdir(parents=True, exist_ok=True)
    csv_path = user_dir / "sales_data.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "name"])
        writer.writerow(["1", "Ada"])
        writer.writerow(["2", "Bob"])

    payload = execute_python(
        "rows = load_csv_import('sales_data')\nrows[0]['name']",
        user_id=77,
        csv_import_storage_dir=str(tmp_path),
    )

    assert payload["status"] == "succeeded"
    assert payload["stderr"] == ""
    assert payload["result"] == "'Ada'"


def test_python_worker_lists_imported_csv_tables(tmp_path: Path) -> None:
    user_dir = tmp_path / "77"
    user_dir.mkdir(parents=True, exist_ok=True)
    (user_dir / "b.csv").write_text("id\n1\n", encoding="utf-8")
    (user_dir / "a.csv").write_text("id\n1\n", encoding="utf-8")

    payload = execute_python(
        "list_csv_imports()",
        user_id=77,
        csv_import_storage_dir=str(tmp_path),
    )

    assert payload["status"] == "succeeded"
    assert payload["result"] == "['a', 'b']"
