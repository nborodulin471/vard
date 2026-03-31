from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base
from app.models.enums import CellExecutionStatus, CellLanguage, CellType


class Cell(Base):
    __tablename__ = "cells"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    notebook_id: Mapped[int] = mapped_column(
        ForeignKey("notebooks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    type: Mapped[CellType] = mapped_column(Enum(CellType, native_enum=False), nullable=False)
    language: Mapped[CellLanguage] = mapped_column(Enum(CellLanguage, native_enum=False), nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False, default="")
    output: Mapped[str | None] = mapped_column(Text, nullable=True)
    execution_status: Mapped[CellExecutionStatus] = mapped_column(
        Enum(CellExecutionStatus, native_enum=False),
        nullable=False,
        default=CellExecutionStatus.IDLE,
        server_default=CellExecutionStatus.IDLE.value,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    notebook = relationship("Notebook", back_populates="cells")
