from app.services import (
    AIAssistantService,
    AuthService,
    CellService,
    ExecutionService,
    NotebookIOService,
    NotebookMemberService,
    NotebookService,
    ProjectService,
    SchemaService,
)


def get_auth_service() -> AuthService:
    return AuthService()


def get_project_service() -> ProjectService:
    return ProjectService()


def get_notebook_service() -> NotebookService:
    return NotebookService()


def get_notebook_io_service() -> NotebookIOService:
    return NotebookIOService()


def get_notebook_member_service() -> NotebookMemberService:
    return NotebookMemberService()


def get_cell_service() -> CellService:
    return CellService()


def get_execution_service() -> ExecutionService:
    return ExecutionService()


def get_ai_assistant_service() -> AIAssistantService:
    return AIAssistantService()


def get_schema_service() -> SchemaService:
    return SchemaService()
