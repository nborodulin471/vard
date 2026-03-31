import asyncio
import re
import tempfile
from pathlib import Path

from app.models.enums import CellExecutionStatus
from app.services.execution.base import TextExecutionResult

MAX_OUTPUT_CHARS = 20_000

# MVP guardrail: block most obvious shell/file destructive function calls.
BLOCKED_R_PATTERNS = [
    r"\bsystem\s*\(",
    r"\bsystem2\s*\(",
    r"\bshell\s*\(",
    r"\bunlink\s*\(",
    r"\bfile\.remove\s*\(",
    r"\bfile\.rename\s*\(",
]

R_CSV_HELPERS = """
.normalize_import_table_name <- function(value) {
  normalized <- tolower(gsub("[^a-zA-Z0-9_]+", "_", trimws(as.character(value))))
  normalized <- gsub("_+", "_", normalized)
  normalized <- gsub("^_+|_+$", "", normalized)
  if (nchar(normalized) == 0) {
    stop("Table name is required.")
  }
  if (grepl("^[0-9]", normalized)) {
    normalized <- paste0("table_", normalized)
  }
  normalized <- substr(normalized, 1, 55)
  if (!grepl("^[a-z_][a-z0-9_]{0,54}$", normalized)) {
    stop("Invalid table name.")
  }
  normalized
}

.csv_import_user_dir <- file.path("%CSV_IMPORT_STORAGE_DIR%", "%USER_ID%")

list_csv_imports <- function() {
  if (!dir.exists(.csv_import_user_dir)) {
    return(character(0))
  }
  files <- list.files(.csv_import_user_dir, pattern = "\\\\.csv$", full.names = FALSE)
  sub("\\\\.csv$", "", files)
}

load_csv_import <- function(table_name, stringsAsFactors = FALSE) {
  normalized <- .normalize_import_table_name(table_name)
  csv_path <- file.path(.csv_import_user_dir, paste0(normalized, ".csv"))
  if (!file.exists(csv_path)) {
    stop(sprintf("CSV import '%s' not found for current user.", normalized))
  }
  read.csv(csv_path, stringsAsFactors = stringsAsFactors)
}
"""


class RProcessRunner:
    def __init__(
        self,
        timeout_seconds: int,
        max_source_size: int,
        rscript_binary: str = "Rscript",
        csv_import_storage_dir: str = "/tmp/vard_csv_imports",
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self.max_source_size = max_source_size
        self.rscript_binary = rscript_binary
        self.csv_import_storage_dir = csv_import_storage_dir

    async def execute(self, source: str, *, user_id: int | None = None) -> TextExecutionResult:
        payload_size = len(source.encode("utf-8"))
        if payload_size > self.max_source_size:
            return TextExecutionResult(
                stdout="",
                stderr=f"Source is too large ({payload_size} bytes). Max allowed is {self.max_source_size} bytes.",
                status=CellExecutionStatus.FAILED,
            )

        user_context_id = user_id if user_id is not None else 0
        source_with_helpers = self._build_source_with_helpers(source, user_context_id)

        blocked_reason = self._validate_source(source_with_helpers)
        if blocked_reason is not None:
            return TextExecutionResult(
                stdout="",
                stderr=blocked_reason,
                status=CellExecutionStatus.FAILED,
            )

        script_path = self._write_temp_script(source_with_helpers)
        process: asyncio.subprocess.Process | None = None

        try:
            process = await asyncio.create_subprocess_exec(
                self.rscript_binary,
                "--vanilla",
                str(script_path),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError:
            self._safe_unlink(script_path)
            return TextExecutionResult(
                stdout="",
                stderr=f"R runtime not found. Install '{self.rscript_binary}' to enable R execution.",
                status=CellExecutionStatus.FAILED,
            )

        try:
            # Dedicated process + timeout keeps API worker responsive on long R scripts.
            stdout_bytes, stderr_bytes = await asyncio.wait_for(process.communicate(), timeout=self.timeout_seconds)
        except TimeoutError:
            process.kill()
            await process.wait()
            return TextExecutionResult(
                stdout="",
                stderr=f"Execution timed out after {self.timeout_seconds} seconds.",
                status=CellExecutionStatus.FAILED,
            )
        finally:
            self._safe_unlink(script_path)

        stdout = self._truncate(stdout_bytes.decode("utf-8", errors="replace"))
        stderr = self._truncate(stderr_bytes.decode("utf-8", errors="replace"))
        if process.returncode == 0:
            return TextExecutionResult(stdout=stdout, stderr=stderr, status=CellExecutionStatus.SUCCEEDED)

        if not stderr.strip():
            stderr = "R execution failed."
        return TextExecutionResult(stdout=stdout, stderr=stderr, status=CellExecutionStatus.FAILED)

    def _validate_source(self, source: str) -> str | None:
        for pattern in BLOCKED_R_PATTERNS:
            if re.search(pattern, source, flags=re.IGNORECASE):
                return "Blocked potentially dangerous R function call in MVP sandbox."
        return None

    def _write_temp_script(self, source: str) -> Path:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".R", delete=False) as temp_file:
            temp_file.write(source)
            return Path(temp_file.name)

    def _build_source_with_helpers(self, source: str, user_id: int) -> str:
        helpers = (
            R_CSV_HELPERS.replace("%CSV_IMPORT_STORAGE_DIR%", self.csv_import_storage_dir.replace("\\", "/"))
            .replace("%USER_ID%", str(user_id))
            .strip()
        )
        return f"{helpers}\n\n{source}"

    def _safe_unlink(self, path: Path) -> None:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            return

    def _truncate(self, value: str) -> str:
        if len(value) <= MAX_OUTPUT_CHARS:
            return value
        return f"{value[:MAX_OUTPUT_CHARS]}\n... output truncated ..."
