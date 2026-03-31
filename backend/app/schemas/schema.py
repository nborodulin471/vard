from pydantic import BaseModel, ConfigDict, Field


class DatabaseColumnSchema(BaseModel):
    name: str
    data_type: str


class DatabaseTableSchema(BaseModel):
    schema_name: str = Field(validation_alias="schema", serialization_alias="schema")
    name: str
    columns: list[DatabaseColumnSchema] = Field(default_factory=list)
    description: str | None = None

    model_config = ConfigDict(populate_by_name=True)


class DatabaseSchemaResponse(BaseModel):
    dialect: str = "postgresql"
    tables: list[DatabaseTableSchema] = Field(default_factory=list)


class CSVImportResponse(BaseModel):
    schema_name: str = Field(validation_alias="schema", serialization_alias="schema")
    table_name: str
    columns: list[str] = Field(default_factory=list)
    imported_rows: int = 0
    description: str | None = None

    model_config = ConfigDict(populate_by_name=True)


class CSVImportItem(BaseModel):
    schema_name: str = Field(validation_alias="schema", serialization_alias="schema")
    table_name: str
    source_file: str | None = None
    imported_rows: int = 0
    columns: list[str] = Field(default_factory=list)
    imported_at: str | None = None
    description: str | None = None

    model_config = ConfigDict(populate_by_name=True)


class CSVImportListResponse(BaseModel):
    imports: list[CSVImportItem] = Field(default_factory=list)
