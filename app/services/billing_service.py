from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import InsufficientFundsError, NotFoundError
from app.models import Transaction, TransactionKind, User


def _load_user_locked(db: Session, user_id: UUID) -> User:
    user = (
        db.query(User)
        .filter(User.id == user_id)
        .with_for_update()
        .one_or_none()
    )
    if user is None:
        raise NotFoundError("Пользователь не найден")
    return user


def credit(
    db: Session,
    user_id: UUID,
    amount: Decimal,
    kind: TransactionKind,
    *,
    reference: str | None = None,
    description: str | None = None,
) -> Transaction:
    if amount <= 0:
        raise ValueError("Сумма начисления должна быть положительной")

    user = _load_user_locked(db, user_id)
    user.balance = (user.balance or Decimal("0")) + amount

    txn = Transaction(
        user_id=user.id,
        amount=amount,
        balance_after=user.balance,
        kind=kind,
        reference=reference,
        description=description,
    )
    db.add(txn)
    db.flush()
    return txn


def debit(
    db: Session,
    user_id: UUID,
    amount: Decimal,
    kind: TransactionKind,
    *,
    reference: str | None = None,
    description: str | None = None,
) -> Transaction:
    if amount <= 0:
        raise ValueError("Сумма списания должна быть положительной")

    user = _load_user_locked(db, user_id)
    if user.balance < amount:
        raise InsufficientFundsError(
            f"Недостаточно кредитов: баланс {user.balance}, требуется {amount}"
        )

    user.balance = user.balance - amount
    txn = Transaction(
        user_id=user.id,
        amount=-amount,
        balance_after=user.balance,
        kind=kind,
        reference=reference,
        description=description,
    )
    db.add(txn)
    db.flush()
    return txn


def adjust(
    db: Session,
    user_id: UUID,
    amount: Decimal,
    *,
    reason: str,
) -> Transaction:
    if amount == 0:
        raise ValueError("Сумма корректировки не может быть нулевой")

    if amount > 0:
        return credit(
            db,
            user_id,
            amount,
            TransactionKind.ADMIN_ADJUST,
            description=reason,
        )
    return debit(
        db,
        user_id,
        -amount,
        TransactionKind.ADMIN_ADJUST,
        description=reason,
    )
