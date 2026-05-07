from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.exceptions import NotFoundError
from app.models import MLModel, Prediction, User
from app.schemas.ml_model import MLModelPublic
from app.schemas.prediction import PredictionCreate, PredictionPublic
from app.services import prediction_service
from app.tasks.prediction import execute_prediction_task

router = APIRouter(prefix="/ml", tags=["ml"])


@router.get("/models", response_model=list[MLModelPublic])
def list_models(
    only_active: bool = Query(default=True),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[MLModel]:
    query = db.query(MLModel)
    if only_active:
        query = query.filter(MLModel.is_active.is_(True))
    return query.order_by(MLModel.display_name).all()


@router.post("/predictions", response_model=PredictionPublic, status_code=202)
def create_prediction(
    payload: PredictionCreate,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> Prediction:
    prediction = prediction_service.submit_prediction(
        db,
        user_id=current.id,
        model_slug=payload.model_slug,
        payload=payload.payload,
    )
    execute_prediction_task.delay(str(prediction.id))
    return prediction


@router.get("/predictions", response_model=list[PredictionPublic])
def list_my_predictions(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> list[Prediction]:
    return (
        db.query(Prediction)
        .filter(Prediction.user_id == current.id)
        .order_by(Prediction.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("/predictions/{prediction_id}", response_model=PredictionPublic)
def get_prediction(
    prediction_id: UUID,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> Prediction:
    prediction = (
        db.query(Prediction)
        .filter(Prediction.id == prediction_id, Prediction.user_id == current.id)
        .one_or_none()
    )
    if prediction is None:
        raise NotFoundError("Предсказание не найдено")
    return prediction
