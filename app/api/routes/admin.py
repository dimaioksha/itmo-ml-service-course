from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.core import security
from app.core.exceptions import ConflictError, NotFoundError
from app.models import (
    MLModel,
    Prediction,
    PredictionStatus,
    Promocode,
    Transaction,
    TransactionKind,
    User,
    UserRole,
)
from app.schemas.billing import TransactionPublic
from app.schemas.ml_model import MLModelCreate, MLModelDetailed, MLModelUpdate
from app.schemas.promocode import PromocodeCreate, PromocodePublic
from app.schemas.user import (
    AdminUserCreate,
    AdminUserUpdate,
    BalanceAdjustRequest,
    UserPublic,
)
from app.services import billing_service

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)


@router.get("/users", response_model=list[UserPublic])
def list_users(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    search: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
) -> list[User]:
    query = db.query(User)
    if search:
        like = f"%{search.lower()}%"
        query = query.filter(func.lower(User.email).like(like))
    return query.order_by(User.created_at.desc()).offset(offset).limit(limit).all()


@router.post("/users", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
def create_user(payload: AdminUserCreate, db: Session = Depends(get_db)) -> User:
    if db.query(User).filter(User.email == payload.email).first():
        raise ConflictError("Пользователь с таким email уже существует")
    user = User(
        email=payload.email,
        hashed_password=security.hash_password(payload.password),
        full_name=payload.full_name,
        role=payload.role,
        balance=payload.initial_balance,
    )
    db.add(user)
    db.flush()

    if payload.initial_balance and payload.initial_balance > 0:
        db.add(
            Transaction(
                user_id=user.id,
                amount=payload.initial_balance,
                balance_after=user.balance,
                kind=TransactionKind.ADMIN_ADJUST,
                description="Стартовый баланс при создании администратором",
            )
        )

    db.commit()
    db.refresh(user)
    return user


@router.patch("/users/{user_id}", response_model=UserPublic)
def update_user(
    user_id: UUID,
    payload: AdminUserUpdate,
    db: Session = Depends(get_db),
) -> User:
    user = db.query(User).filter(User.id == user_id).one_or_none()
    if user is None:
        raise NotFoundError("Пользователь не найден")
    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.password:
        user.hashed_password = security.hash_password(payload.password)
    db.commit()
    db.refresh(user)
    return user


@router.post("/users/{user_id}/balance", response_model=TransactionPublic)
def adjust_user_balance(
    user_id: UUID,
    payload: BalanceAdjustRequest,
    db: Session = Depends(get_db),
) -> Transaction:
    txn = billing_service.adjust(db, user_id, Decimal(payload.amount), reason=payload.reason)
    db.commit()
    return txn


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: UUID, db: Session = Depends(get_db)) -> None:
    user = db.query(User).filter(User.id == user_id).one_or_none()
    if user is None:
        raise NotFoundError("Пользователь не найден")
    if user.role == UserRole.ADMIN:
        raise ConflictError("Нельзя удалять администратора")
    db.delete(user)
    db.commit()


@router.get("/models", response_model=list[MLModelDetailed])
def list_all_models(db: Session = Depends(get_db)) -> list[MLModel]:
    return db.query(MLModel).order_by(MLModel.created_at.desc()).all()


@router.post("/models", response_model=MLModelDetailed, status_code=status.HTTP_201_CREATED)
def create_model(payload: MLModelCreate, db: Session = Depends(get_db)) -> MLModel:
    if db.query(MLModel).filter(MLModel.slug == payload.slug).first():
        raise ConflictError("Модель с таким slug уже существует")
    ml = MLModel(
        slug=payload.slug,
        display_name=payload.display_name,
        description=payload.description,
        model_type=payload.model_type,
        cost_per_call=payload.cost_per_call,
        config=payload.config,
        is_active=payload.is_active,
    )
    db.add(ml)
    db.commit()
    db.refresh(ml)
    return ml


@router.patch("/models/{model_id}", response_model=MLModelDetailed)
def update_model(
    model_id: UUID,
    payload: MLModelUpdate,
    db: Session = Depends(get_db),
) -> MLModel:
    ml = db.query(MLModel).filter(MLModel.id == model_id).one_or_none()
    if ml is None:
        raise NotFoundError("Модель не найдена")
    update = payload.model_dump(exclude_unset=True)
    for key, value in update.items():
        setattr(ml, key, value)
    db.commit()
    db.refresh(ml)
    return ml


@router.get("/promocodes", response_model=list[PromocodePublic])
def list_promocodes(db: Session = Depends(get_db)) -> list[Promocode]:
    return db.query(Promocode).order_by(Promocode.created_at.desc()).all()


@router.post("/promocodes", response_model=PromocodePublic, status_code=status.HTTP_201_CREATED)
def create_promocode(payload: PromocodeCreate, db: Session = Depends(get_db)) -> Promocode:
    if db.query(Promocode).filter(Promocode.code == payload.code).first():
        raise ConflictError("Промокод с таким кодом уже существует")
    promo = Promocode(**payload.model_dump())
    db.add(promo)
    db.commit()
    db.refresh(promo)
    return promo


@router.delete("/promocodes/{promocode_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_promocode(promocode_id: UUID, db: Session = Depends(get_db)) -> None:
    promo = db.query(Promocode).filter(Promocode.id == promocode_id).one_or_none()
    if promo is None:
        raise NotFoundError("Промокод не найден")
    db.delete(promo)
    db.commit()


@router.get("/stats")
def overall_stats(db: Session = Depends(get_db)) -> dict:
    users_total = db.query(func.count(User.id)).scalar() or 0
    active_users = (
        db.query(func.count(User.id)).filter(User.is_active.is_(True)).scalar() or 0
    )
    predictions_total = db.query(func.count(Prediction.id)).scalar() or 0
    predictions_completed = (
        db.query(func.count(Prediction.id))
        .filter(Prediction.status == PredictionStatus.COMPLETED)
        .scalar()
        or 0
    )
    predictions_failed = (
        db.query(func.count(Prediction.id))
        .filter(Prediction.status == PredictionStatus.FAILED)
        .scalar()
        or 0
    )
    credits_spent = (
        db.query(func.coalesce(func.sum(-Transaction.amount), 0))
        .filter(Transaction.kind == TransactionKind.PREDICTION_CHARGE)
        .scalar()
        or 0
    )
    credits_topup = (
        db.query(func.coalesce(func.sum(Transaction.amount), 0))
        .filter(Transaction.kind == TransactionKind.TOPUP)
        .scalar()
        or 0
    )

    return {
        "users_total": users_total,
        "active_users": active_users,
        "predictions_total": predictions_total,
        "predictions_completed": predictions_completed,
        "predictions_failed": predictions_failed,
        "credits_spent": float(credits_spent),
        "credits_topped_up": float(credits_topup),
    }
