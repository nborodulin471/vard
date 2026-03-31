from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.ai import AISchemaContext
from app.services.schema_service import SchemaService


class AISchemaContextService:
    """
    Простой адаптер схемы БД для AI.

    Берет схему из SchemaService и переводит ее в AISchemaContext
    без дополнительной бизнес-логики.
    """

    def __init__(self, schema_service: SchemaService | None = None) -> None:
        self.schema_service = schema_service or SchemaService()

    async def build_schema_context(self, db: AsyncSession) -> AISchemaContext | None:
        try:
            schema = await self.schema_service.get_database_schema(db)
        except Exception:
            # AI должен продолжать работать даже если снимок схемы сейчас не читается.
            return None

        if not schema.tables:
            return None

        tables: list[dict[str, object]] = []
        for table in schema.tables:
            table_name = f"{table.schema_name}.{table.name}" if table.schema_name else table.name
            columns = [{"name": column.name, "data_type": column.data_type} for column in table.columns]
            tables.append({"name": table_name, "columns": columns})

        return AISchemaContext(dialect=schema.dialect, tables=tables)
