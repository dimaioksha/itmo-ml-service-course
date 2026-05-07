from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core import security
from app.core.exceptions import AuthError
from app.models import User
from app.schemas.auth import LoginRequest, RefreshRequest, RegisterRequest, TokenPair
from app.schemas.user import UserPublic
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> User:
    return auth_service.register_user(db, payload)


@router.post("/login", response_model=TokenPair)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenPair:
    user = auth_service.authenticate(db, payload.email, payload.password)
    access, refresh = auth_service.issue_token_pair(user)
    return TokenPair(access_token=access, refresh_token=refresh)


@router.post("/login/form", response_model=TokenPair, include_in_schema=False)
def login_form(
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> TokenPair:
    user = auth_service.authenticate(db, form.username, form.password)
    access, refresh = auth_service.issue_token_pair(user)
    return TokenPair(access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=TokenPair)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenPair:
    try:
        decoded = security.decode_token(payload.refresh_token)
    except ValueError as exc:
        raise AuthError("Недействительный refresh-токен") from exc
    if decoded.get("type") != "refresh":
        raise AuthError("Ожидался refresh-токен")

    user = db.query(User).filter(User.id == decoded["sub"]).one_or_none()
    if user is None or not user.is_active:
        raise AuthError("Учётная запись не найдена или отключена")

    access, refresh_token = auth_service.issue_token_pair(user)
    return TokenPair(access_token=access, refresh_token=refresh_token)
