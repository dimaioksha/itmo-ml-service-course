import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.ml_model import ModelType


class MLModelPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: uuid.UUID
    slug: str
    display_name: str
    description: str | None
    model_type: ModelType
    cost_per_call: Decimal
    is_active: bool
    created_at: datetime


class MLModelDetailed(MLModelPublic):
    config: dict[str, Any]
    updated_at: datetime


class MLModelCreate(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    slug: str = Field(min_length=2, max_length=80, pattern=r"^[a-z0-9_\-]+$")
    display_name: str = Field(min_length=1, max_length=160)
    description: str | None = None
    model_type: ModelType
    cost_per_call: Decimal = Field(ge=0)
    config: dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True


class MLModelUpdate(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    display_name: str | None = None
    description: str | None = None
    cost_per_call: Decimal | None = Field(default=None, ge=0)
    config: dict[str, Any] | None = None
    is_active: bool | None = None
