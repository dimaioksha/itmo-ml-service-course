from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models import Promocode, PromocodeRedemption, TransactionKind
from app.services import billing_service


def redeem(db: Session, user_id: UUID, code: str) -> tuple[Decimal, Decimal]:
    promo = (
        db.query(Promocode)
        .filter(Promocode.code == code)
        .with_for_update()
        .one_or_none()
    )
    if promo is None or not promo.is_active:
        raise NotFoundError("Промокод недействителен")

    now = datetime.now(timezone.utc)
    if promo.valid_from and promo.valid_from > now:
        raise ConflictError("Промокод ещё не активен")
    if promo.valid_until and promo.valid_until < now:
        raise ConflictError("Срок действия промокода истёк")
    if promo.max_redemptions is not None and promo.redeemed_count >= promo.max_redemptions:
        raise ConflictError("Лимит активаций промокода исчерпан")

    redemption = PromocodeRedemption(
        promocode_id=promo.id,
        user_id=user_id,
        credited=promo.credits,
    )
    db.add(redemption)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Этот промокод уже был активирован") from exc

    promo.redeemed_count += 1
    txn = billing_service.credit(
        db,
        user_id,
        promo.credits,
        TransactionKind.PROMOCODE,
        reference=promo.code,
        description=f"Активация промокода {promo.code}",
    )
    db.commit()
    return promo.credits, txn.balance_after
