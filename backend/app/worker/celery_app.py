"""
Celery configuration for scheduled tasks
"""
from celery import Celery
from celery.schedules import crontab
from app.core.config import settings

# Create Celery app
celery_app = Celery(
    "context_sync_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

# Configure Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=50,
)

# Periodic task schedule
celery_app.conf.beat_schedule = {
    "sync-all-services": {
        "task": "app.worker.tasks.sync_all_services",
        "schedule": crontab(
            hour=f"*/{settings.SYNC_INTERVAL_HOURS}",
            minute=0
        ),  # Every N hours
    },
}

# Auto-discover tasks
celery_app.autodiscover_tasks(["app.worker"])
