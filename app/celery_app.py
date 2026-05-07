from celery import Celery

from app.config import settings


celery_app = Celery(
    "mlservice",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks.prediction"],
)

celery_app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_default_queue="predictions",
    task_track_started=True,
    timezone="UTC",
    enable_utc=True,
    task_time_limit=settings.ml_prediction_timeout_seconds + 30,
    task_soft_time_limit=settings.ml_prediction_timeout_seconds,
)
