"""Интеграционные тесты биллинга через реальный PostgreSQL.

Запускаются автоматически если переменная PYTEST_INTEGRATION=1 и доступна БД.
"""
from __future__ import annotations

import os
from decimal import Decimal

import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("PYTEST_INTEGRATION") != "1",
    reason="Требуется доступная БД (PYTEST_INTEGRATION=1)",
)


@pytest.fixture()
def session():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.config import settings
    from app.database import Base
    from app import models  # noqa: F401

    engine = create_engine(settings.database_url)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    s = Session()
    yield s
    s.rollback()
    s.close()


def test_credit_then_debit(session) -> None:
    from app.core.security import hash_password
    from app.models import TransactionKind, User
    from app.services import billing_service

    user = User(
        email=f"billing-{os.urandom(4).hex()}@test.local",
        hashed_password=hash_password("password123"),
        balance=Decimal("0"),
    )
    session.add(user)
    session.commit()

    billing_service.credit(session, user.id, Decimal("50"), TransactionKind.TOPUP, description="test")
    session.commit()
    session.refresh(user)
    assert user.balance == Decimal("50")

    billing_service.debit(session, user.id, Decimal("20"), TransactionKind.PREDICTION_CHARGE)
    session.commit()
    session.refresh(user)
    assert user.balance == Decimal("30")


def test_debit_insufficient_funds(session) -> None:
    from app.core.exceptions import InsufficientFundsError
    from app.core.security import hash_password
    from app.models import TransactionKind, User
    from app.services import billing_service

    user = User(
        email=f"poor-{os.urandom(4).hex()}@test.local",
        hashed_password=hash_password("password123"),
        balance=Decimal("5"),
    )
    session.add(user)
    session.commit()

    with pytest.raises(InsufficientFundsError):
        billing_service.debit(session, user.id, Decimal("10"), TransactionKind.PREDICTION_CHARGE)
