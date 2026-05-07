from decimal import Decimal

from sqlalchemy.orm import Session

from app.config import settings
from app.core import security
from app.database import SessionLocal
from app.models import (
    MLModel,
    ModelType,
    Promocode,
    Transaction,
    TransactionKind,
    User,
    UserRole,
)


def ensure_admin(db: Session) -> User:
    admin = db.query(User).filter(User.email == settings.admin_email).one_or_none()
    if admin:
        return admin

    initial_balance = Decimal(str(settings.admin_initial_balance))
    admin = User(
        email=settings.admin_email,
        hashed_password=security.hash_password(settings.admin_password),
        full_name="Service Administrator",
        role=UserRole.ADMIN,
        balance=initial_balance,
    )
    db.add(admin)
    db.flush()
    if initial_balance > 0:
        db.add(
            Transaction(
                user_id=admin.id,
                amount=initial_balance,
                balance_after=admin.balance,
                kind=TransactionKind.ADMIN_ADJUST,
                description="Стартовый баланс администратора",
            )
        )
    return admin


def ensure_models(db: Session) -> None:
    defaults = [
        dict(
            slug="linear-classifier",
            display_name="Линейный классификатор (3 класса)",
            description=(
                "Логистическая регрессия со случайно сгенерированными весами. "
                "На вход — список из 8 числовых признаков, на выход — метка класса "
                "и вероятности."
            ),
            model_type=ModelType.LINEAR,
            cost_per_call=Decimal("1"),
            config={
                "n_features": 8,
                "classes": ["low", "medium", "high"],
            },
        ),
        dict(
            slug="openrouter-chat",
            display_name="OpenRouter Chat (LLM)",
            description=(
                "Генеративный чат через OpenRouter. На вход — `prompt`, "
                "на выход — текстовый ответ модели."
            ),
            model_type=ModelType.LLM,
            cost_per_call=Decimal("5"),
            config={
                "model": settings.openrouter_default_model,
                "system_prompt": "Ты — ассистент ML-сервиса. Отвечай кратко и по делу.",
                "max_tokens": 512,
                "temperature": 0.7,
            },
        ),
    ]
    for spec in defaults:
        existing = db.query(MLModel).filter(MLModel.slug == spec["slug"]).one_or_none()
        if existing:
            continue
        db.add(MLModel(**spec))


def ensure_welcome_promo(db: Session) -> None:
    code = "WELCOME100"
    if db.query(Promocode).filter(Promocode.code == code).one_or_none():
        return
    db.add(
        Promocode(
            code=code,
            credits=Decimal("100"),
            max_redemptions=None,
            is_active=True,
        )
    )


def main() -> None:
    db = SessionLocal()
    try:
        ensure_admin(db)
        ensure_models(db)
        ensure_welcome_promo(db)
        db.commit()
        print("Seed completed.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
