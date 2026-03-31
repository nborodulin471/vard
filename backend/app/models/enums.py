from enum import Enum


class CellType(str, Enum):
    CODE = "code"
    MARKDOWN = "markdown"


class CellLanguage(str, Enum):
    PYTHON = "python"
    SQL = "sql"
    R = "r"
    MARKDOWN = "markdown"


class CellExecutionStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ExecutionSessionStatus(str, Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    FAILED = "failed"


class NotebookRole(str, Enum):
    OWNER = "owner"
    EDITOR = "editor"
    VIEWER = "viewer"
