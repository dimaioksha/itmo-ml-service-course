import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class PromocodeRedeemRequest(BaseModel):
    code: str = Field(min_length=1, max_length=64)


class PromocodeCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    credits: Decimal = Field(gt=0)
    max_redemptions: int | None = Field(default=None, ge=1)
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    is_active: bool = True


class PromocodePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    credits: Decimal
    max_redemptions: int | None
    redeemed_count: int
    valid_from: datetime | None
    valid_until: datetime | None
    is_active: bool
    created_at: datetime


class PromocodeRedeemResponse(BaseModel):
    credits_added: Decimal
    new_balance: Decimal
