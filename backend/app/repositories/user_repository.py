from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User


class UserRepository:
    """Репозиторий пользователей."""

    async def get_user_by_id(self, db: AsyncSession, user_id: int) -> User | None:
        """Возвращает пользователя по id."""
        result = await db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_user_by_email(self, db: AsyncSession, email: str) -> User | None:
        """Возвращает пользователя по email."""
        result = await db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def create_user(self, db: AsyncSession, email: str, name: str, password_hash: str) -> User:
        """Создает нового пользователя."""
        user = User(email=email, name=name, password_hash=password_hash)
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user
