from __future__ import annotations

import time
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.ml.linear import predict_linear
from app.ml.openrouter import predict_llm
from app.models import (
    MLModel,
    ModelType,
    Prediction,
    PredictionStatus,
    Transaction,
    TransactionKind,
)
from app.services import billing_service


def _resolve_model(db: Session, slug: str) -> MLModel:
    ml_model = db.query(MLModel).filter(MLModel.slug == slug).one_or_none()
    if ml_model is None:
        raise NotFoundError(f"Модель `{slug}` не найдена")
    if not ml_model.is_active:
        raise ConflictError(f"Модель `{slug}` отключена")
    return ml_model


def submit_prediction(
    db: Session,
    *,
    user_id: UUID,
    model_slug: str,
    payload: dict,
) -> Prediction:
    ml_model = _resolve_model(db, model_slug)

    billing_service.debit(
        db,
        user_id,
        ml_model.cost_per_call,
        TransactionKind.PREDICTION_CHARGE,
        description=f"Списание за предсказание модели {ml_model.slug}",
    )

    prediction = Prediction(
        user_id=user_id,
        model_id=ml_model.id,
        status=PredictionStatus.PENDING,
        input_payload=payload,
        cost=ml_model.cost_per_call,
    )
    db.add(prediction)
    db.flush()

    last_txn = (
        db.query(Transaction)
        .filter_by(user_id=user_id)
        .order_by(Transaction.created_at.desc())
        .first()
    )
    if last_txn is not None:
        last_txn.reference = str(prediction.id)

    db.commit()
    db.refresh(prediction)
    return prediction


def execute_prediction(db: Session, prediction_id: UUID) -> Prediction:
    prediction = (
        db.query(Prediction).filter(Prediction.id == prediction_id).with_for_update().one_or_none()
    )
    if prediction is None:
        raise NotFoundError("Заявка на предсказание не найдена")
    if prediction.status not in {PredictionStatus.PENDING, PredictionStatus.PROCESSING}:
        return prediction

    prediction.status = PredictionStatus.PROCESSING
    db.flush()

    ml_model = db.query(MLModel).filter(MLModel.id == prediction.model_id).one()
    started = time.perf_counter()
    try:
        if ml_model.model_type == ModelType.LINEAR:
            output = predict_linear(prediction.input_payload, ml_model.config or {})
        elif ml_model.model_type == ModelType.LLM:
            output = predict_llm(prediction.input_payload, ml_model.config or {})
        else:
            raise ValueError(f"Тип модели не поддерживается: {ml_model.model_type}")
    except Exception as exc:
        prediction.status = PredictionStatus.FAILED
        prediction.error_message = str(exc)[:1000]
        prediction.duration_ms = int((time.perf_counter() - started) * 1000)
        prediction.completed_at = datetime.now(timezone.utc)
        billing_service.credit(
            db,
            prediction.user_id,
            Decimal(prediction.cost),
            TransactionKind.PREDICTION_REFUND,
            reference=str(prediction.id),
            description="Возврат за неуспешное предсказание",
        )
        db.commit()
        return prediction

    prediction.status = PredictionStatus.COMPLETED
    prediction.output_payload = output
    prediction.duration_ms = int((time.perf_counter() - started) * 1000)
    prediction.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(prediction)
    return prediction
