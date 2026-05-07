from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.auth import RegisterRequest
from app.schemas.billing import TopupRequest
from app.schemas.ml_model import MLModelCreate, ModelType
from app.schemas.promocode import PromocodeCreate


def test_register_validates_password_min_length() -> None:
    with pytest.raises(ValidationError):
        RegisterRequest(email="a@b.com", password="short")


def test_topup_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        TopupRequest(amount=Decimal("0"))
    with pytest.raises(ValidationError):
        TopupRequest(amount=Decimal("-1"))
    assert TopupRequest(amount=Decimal("10")).amount == Decimal("10")


def test_ml_model_slug_pattern() -> None:
    with pytest.raises(ValidationError):
        MLModelCreate(
            slug="Bad Slug!",
            display_name="x",
            model_type=ModelType.LINEAR,
            cost_per_call=Decimal("1"),
        )
    ok = MLModelCreate(
        slug="ok-slug-1",
        display_name="ok",
        model_type=ModelType.LINEAR,
        cost_per_call=Decimal("1"),
    )
    assert ok.slug == "ok-slug-1"


def test_promocode_credits_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        PromocodeCreate(code="X", credits=Decimal("0"))
    PromocodeCreate(code="X", credits=Decimal("10"))
