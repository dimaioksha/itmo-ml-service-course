import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class TransactionKind(str, enum.Enum):
    TOPUP = "topup"
    PREDICTION_CHARGE = "prediction_charge"
    PREDICTION_REFUND = "prediction_refund"
    PROMOCODE = "promocode"
    WELCOME_BONUS = "welcome_bonus"
    ADMIN_ADJUST = "admin_adjust"


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        Index("ix_transactions_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(precision=14, scale=2), nullable=False)
    balance_after: Mapped[Decimal] = mapped_column(Numeric(precision=14, scale=2), nullable=False)
    kind: Mapped[TransactionKind] = mapped_column(
        Enum(
            TransactionKind,
            name="transaction_kind",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    user: Mapped["User"] = relationship(back_populates="transactions")  # noqa: F821
