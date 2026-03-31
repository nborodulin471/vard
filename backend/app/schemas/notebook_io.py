from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.models.enums import CellExecutionStatus, CellLanguage, CellType
from app.schemas.cell_output import CellOutput
from app.schemas.notebook import NotebookRead

APP_NOTEBOOK_FORMAT = "collab_ide_notebook"
APP_NOTEBOOK_VERSION = "1.0"
NotebookTransferFormat = Literal["app_json", "ipynb"]


class NotebookDocumentMeta(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    metadata: dict[str, Any] = Field(default_factory=dict)


class NotebookDocumentCell(BaseModel):
    order_index: int = Field(ge=0)
    type: CellType
    language: CellLanguage
    source: str = ""
    output: CellOutput | None = None
    execution_status: CellExecutionStatus = CellExecutionStatus.IDLE

    @model_validator(mode="after")
    def validate_cell_language(self) -> "NotebookDocumentCell":
        if self.type == CellType.MARKDOWN and self.language != CellLanguage.MARKDOWN:
            raise ValueError("Markdown cell must use language 'markdown'.")

        if self.type == CellType.CODE and self.language == CellLanguage.MARKDOWN:
            raise ValueError("Code cell cannot use language 'markdown'.")

        return self


class NotebookAppDocument(BaseModel):
    format: Literal[APP_NOTEBOOK_FORMAT] = APP_NOTEBOOK_FORMAT
    version: Literal[APP_NOTEBOOK_VERSION] = APP_NOTEBOOK_VERSION
    notebook: NotebookDocumentMeta
    cells: list[NotebookDocumentCell] = Field(default_factory=list)


class NotebookImportResponse(BaseModel):
    format: Literal["app_json"] = "app_json"
    notebook: NotebookRead
    imported_cells: int
