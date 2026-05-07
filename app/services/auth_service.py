from decimal import Decimal

from sqlalchemy.orm import Session

from app.config import settings
from app.core import security
from app.core.exceptions import AuthError, ConflictError
from app.models import Transaction, TransactionKind, User, UserRole
from app.schemas.auth import RegisterRequest


def register_user(db: Session, payload: RegisterRequest) -> User:
    existing = db.query(User).filter(User.email == payload.email).one_or_none()
    if existing:
        raise ConflictError("Пользователь с таким email уже существует")

    bonus = Decimal(str(settings.welcome_bonus_credits))
    user = User(
        email=payload.email,
        hashed_password=security.hash_password(payload.password),
        full_name=payload.full_name,
        role=UserRole.USER,
        balance=bonus,
    )
    db.add(user)
    db.flush()

    if bonus > 0:
        db.add(
            Transaction(
                user_id=user.id,
                amount=bonus,
                balance_after=user.balance,
                kind=TransactionKind.WELCOME_BONUS,
                description="Стартовый бонус новому пользователю",
            )
        )

    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.query(User).filter(User.email == email).one_or_none()
    if not user or not security.verify_password(password, user.hashed_password):
        raise AuthError("Неверный email или пароль")
    if not user.is_active:
        raise AuthError("Учётная запись отключена")
    return user


def issue_token_pair(user: User) -> tuple[str, str]:
    access = security.create_access_token(subject=str(user.id), role=user.role.value)
    refresh = security.create_refresh_token(subject=str(user.id))
    return access, refresh
