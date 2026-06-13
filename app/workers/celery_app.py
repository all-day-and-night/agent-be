from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "agent-be",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.celery_tasks"],
)

celery_app.conf.update(
    task_serializer=settings.celery_task_serializer,
    result_serializer="json",
    accept_content=["json"],
    result_expires=settings.celery_result_expires,
    timezone="Asia/Seoul",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,           # 처리 완료 후 ACK — 워커 크래시 시 재처리 보장
    worker_prefetch_multiplier=1,  # 공정한 작업 분배 (long-running 태스크에 필수)
    task_routes={
        "app.workers.celery_tasks.process_batch_llm_request": {"queue": "llm"},
        "app.workers.celery_tasks.embed_and_store_document": {"queue": "embedding"},
        "app.workers.celery_tasks.cleanup_expired_sessions": {"queue": "maintenance"},
    },
    beat_schedule={
        "cleanup-expired-sessions": {
            "task": "app.workers.celery_tasks.cleanup_expired_sessions",
            "schedule": crontab(hour=3, minute=0),  # 매일 새벽 3시
        },
    },
)
