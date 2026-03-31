from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.repositories.user_repository import UserRepository
from app.schemas import LoginRequest, RegisterRequest, TokenResponse, UserRead


class AuthService:
    def __init__(self, repository: UserRepository | None = None) -> None:
        self.repository = repository or UserRepository()

    async def register(self, db: AsyncSession, payload: RegisterRequest) -> TokenResponse:
        normalized_name = payload.name.strip()
        normalized_email = payload.email.strip().lower()
        if not normalized_name:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Name must not be empty")

        existing_user = await self.repository.get_user_by_email(db, normalized_email)
        if existing_user is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

        password_hash = hash_password(payload.password)
        user = await self.repository.create_user(
            db,
            email=normalized_email,
            name=normalized_name,
            password_hash=password_hash,
        )
        return self._build_token_response(user)

    async def login(self, db: AsyncSession, payload: LoginRequest) -> TokenResponse:
        user = await self.repository.get_user_by_email(db, payload.email.strip().lower())
        if user is None or not verify_password(payload.password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

        return self._build_token_response(user)

    def _build_token_response(self, user: User) -> TokenResponse:
        expires_in = settings.jwt_access_token_expire_minutes * 60
        token = create_access_token(
            subject=str(user.id),
            expires_delta=timedelta(minutes=settings.jwt_access_token_expire_minutes),
        )
        return TokenResponse(
            access_token=token,
            token_type="bearer",
            expires_in=expires_in,
            user=UserRead.model_validate(user),
        )
