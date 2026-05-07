from collections.abc import Generator
from uuid import UUID

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core import security
from app.core.exceptions import AuthError, ForbiddenError
from app.database import SessionLocal
from app.models import User, UserRole

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    db: Session = Depends(get_db),
    token: str | None = Depends(oauth2_scheme),
) -> User:
    if not token:
        raise AuthError("Требуется авторизация")
    try:
        payload = security.decode_token(token)
    except ValueError as exc:
        raise AuthError("Недействительный токен") from exc
    if payload.get("type") != "access":
        raise AuthError("Ожидался access-токен")
    sub = payload.get("sub")
    if not sub:
        raise AuthError("Некорректный токен")
    try:
        user_id = UUID(sub)
    except ValueError as exc:
        raise AuthError("Некорректный токен") from exc

    user = db.query(User).filter(User.id == user_id).one_or_none()
    if user is None or not user.is_active:
        raise AuthError("Учётная запись не найдена или отключена")
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != UserRole.ADMIN:
        raise ForbiddenError("Требуются права администратора")
    return current_user
