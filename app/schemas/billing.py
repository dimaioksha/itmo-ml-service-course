import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.transaction import TransactionKind


class TopupRequest(BaseModel):
    amount: Decimal = Field(gt=0, description="Сумма пополнения в кредитах")


class BalanceResponse(BaseModel):
    balance: Decimal


class TransactionPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    amount: Decimal
    balance_after: Decimal
    kind: TransactionKind
    reference: str | None
    description: str | None
    created_at: datetime
