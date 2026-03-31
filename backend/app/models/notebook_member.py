from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base
from app.models.enums import NotebookRole


class NotebookMember(Base):
    __tablename__ = "notebook_members"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )
    notebook_id: Mapped[int] = mapped_column(
        ForeignKey("notebooks.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )
    role: Mapped[NotebookRole] = mapped_column(
        Enum(NotebookRole, native_enum=False),
        nullable=False,
        default=NotebookRole.VIEWER,
        server_default=NotebookRole.VIEWER.value,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user = relationship("User", back_populates="notebook_members")
    notebook = relationship("Notebook", back_populates="members")
