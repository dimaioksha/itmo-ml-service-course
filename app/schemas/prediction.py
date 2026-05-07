import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.prediction import PredictionStatus


class PredictionCreate(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    model_slug: str = Field(description="Идентификатор модели, например `linear-classifier`")
    payload: dict[str, Any] = Field(
        description="Полезная нагрузка: для линейной модели — `features`, для LLM — `prompt`",
        examples=[
            {"features": [0.1, 0.5, 1.2, -0.3]},
            {"prompt": "Объясни, что такое биллинг в ML-сервисе"},
        ],
    )


class PredictionPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: uuid.UUID
    user_id: uuid.UUID
    model_id: uuid.UUID
    status: PredictionStatus
    cost: Decimal
    input_payload: dict[str, Any]
    output_payload: dict[str, Any] | None
    error_message: str | None
    duration_ms: int | None
    created_at: datetime
    completed_at: datetime | None
