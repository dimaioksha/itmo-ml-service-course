from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models import Transaction, TransactionKind, User
from app.schemas.billing import BalanceResponse, TopupRequest, TransactionPublic
from app.schemas.promocode import PromocodeRedeemRequest, PromocodeRedeemResponse
from app.services import billing_service, promocode_service

router = APIRouter(prefix="/billing", tags=["billing"])


@router.get("/balance", response_model=BalanceResponse)
def my_balance(current: User = Depends(get_current_user)) -> BalanceResponse:
    return BalanceResponse(balance=current.balance)


@router.get("/transactions", response_model=list[TransactionPublic])
def my_transactions(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> list[Transaction]:
    return (
        db.query(Transaction)
        .filter(Transaction.user_id == current.id)
        .order_by(Transaction.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.post("/topup", response_model=TransactionPublic)
def topup_balance(
    payload: TopupRequest,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> Transaction:
    txn = billing_service.credit(
        db,
        current.id,
        payload.amount,
        TransactionKind.TOPUP,
        description="Пополнение баланса (мок платежа)",
    )
    db.commit()
    return txn


@router.post("/redeem", response_model=PromocodeRedeemResponse)
def redeem_promocode(
    payload: PromocodeRedeemRequest,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> PromocodeRedeemResponse:
    credits, balance = promocode_service.redeem(db, current.id, payload.code)
    return PromocodeRedeemResponse(credits_added=credits, new_balance=balance)
