from celery import Celery
from celery.schedules import crontab
from app.core.config import settings

celery_app = Celery(
    "realgen_workers",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"]
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_track_started=True,
    # Retry configuration: max_retries=3 with exponential backoff
    task_autoretry_for=(Exception,),
    task_max_retries=3,
    task_default_retry_delay=60,  # 60 seconds for first retry
    # Task routing: separate queues for different task types
    task_routes={
        "tasks.process_buyer_message": {"queue": "ai_processing"},
        "tasks.send_message": {"queue": "messaging"},
        "tasks.handle_handoff": {"queue": "notifications"},
        "tasks.recalculate_lead_score": {"queue": "scoring"},
    },
    # Error handling
    task_reject_on_worker_lost=True,
    task_acks_late=True,
)
