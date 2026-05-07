from uuid import UUID

from app.celery_app import celery_app
from app.database import SessionLocal
from app.services import prediction_service


@celery_app.task(name="predictions.execute", bind=True, max_retries=2, default_retry_delay=10)
def execute_prediction_task(self, prediction_id: str) -> dict:
    db = SessionLocal()
    try:
        prediction = prediction_service.execute_prediction(db, UUID(prediction_id))
        return {
            "id": str(prediction.id),
            "status": prediction.status.value,
            "duration_ms": prediction.duration_ms,
        }
    finally:
        db.close()
