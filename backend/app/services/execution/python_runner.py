import asyncio
import json
import sys
from pathlib import Path

from app.models.enums import CellExecutionStatus
from app.services.execution.base import TextExecutionResult


class PythonProcessRunner:
    def __init__(self, timeout_seconds: int, max_source_size: int, csv_import_storage_dir: str) -> None:
        self.timeout_seconds = timeout_seconds
        self.max_source_size = max_source_size
        self.csv_import_storage_dir = csv_import_storage_dir
        self.worker_path = Path(__file__).with_name("python_worker.py")

    async def execute(self, source: str, *, user_id: int | None = None) -> TextExecutionResult:
        payload_size = len(source.encode("utf-8"))
        if payload_size > self.max_source_size:
            return TextExecutionResult(
                stdout="",
                stderr=f"Source is too large ({payload_size} bytes). Max allowed is {self.max_source_size} bytes.",
                result=None,
                status=CellExecutionStatus.FAILED,
            )

        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-I",
            str(self.worker_path),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            # Dedicated process + timeout protects API worker from infinite loops.
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                process.communicate(
                    input=json.dumps(
                        {
                            "source": source,
                            "user_id": user_id,
                            "csv_import_storage_dir": self.csv_import_storage_dir,
                        }
                    ).encode("utf-8")
                ),
                timeout=self.timeout_seconds,
            )
        except TimeoutError:
            process.kill()
            await process.wait()
            return TextExecutionResult(
                stdout="",
                stderr=f"Execution timed out after {self.timeout_seconds} seconds.",
                result=None,
                status=CellExecutionStatus.FAILED,
            )

        if process.returncode != 0:
            process_stderr = stderr_bytes.decode("utf-8", errors="replace").strip()
            return TextExecutionResult(
                stdout="",
                stderr=process_stderr or "Execution process failed before producing a result.",
                result=None,
                status=CellExecutionStatus.FAILED,
            )

        try:
            payload = json.loads(stdout_bytes.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return TextExecutionResult(
                stdout="",
                stderr="Execution process returned malformed payload.",
                result=None,
                status=CellExecutionStatus.FAILED,
            )

        status_value = payload.get("status")
        status = (
            CellExecutionStatus.SUCCEEDED
            if status_value == CellExecutionStatus.SUCCEEDED.value
            else CellExecutionStatus.FAILED
        )

        worker_stderr = str(payload.get("stderr", ""))
        process_stderr = stderr_bytes.decode("utf-8", errors="replace").strip()
        if process_stderr:
            worker_stderr = f"{worker_stderr}\n{process_stderr}".strip()

        raw_result = payload.get("result")
        result = None if raw_result is None else str(raw_result)

        return TextExecutionResult(
            stdout=str(payload.get("stdout", "")),
            stderr=worker_stderr,
            result=result,
            status=status,
        )
