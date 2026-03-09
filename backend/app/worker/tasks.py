"""
Celery tasks for scheduled operations
"""
import asyncio
from celery import Task
from sqlalchemy import select

from app.worker.celery_app import celery_app
from app.db.base import AsyncSessionLocal
from app.db.models import Service
from app.services.sync_service import trigger_service_sync


class AsyncTask(Task):
    """Base task class that supports async functions"""

    def __call__(self, *args, **kwargs):
        loop = asyncio.get_event_loop()
        return loop.run_until_complete(self.run(*args, **kwargs))


@celery_app.task(name="app.worker.tasks.sync_all_services", base=AsyncTask, bind=True)
async def sync_all_services(self):
    """
    Periodic task to sync all active services.
    Runs every N hours based on SYNC_INTERVAL_HOURS setting.
    """
    print("Starting scheduled sync for all services")

    async with AsyncSessionLocal() as db:
        # Get all active services
        query = select(Service).where(Service.status == "active")
        result = await db.execute(query)
        services = result.scalars().all()

        print(f"Found {len(services)} services to sync")

        # Sync each service
        for service in services:
            try:
                print(f"Syncing service: {service.name}")
                await trigger_service_sync(
                    str(service.id),
                    sync_type="scheduled",
                    force=False,
                )
            except Exception as e:
                print(f"Error syncing service {service.name}: {str(e)}")
                continue

    print("Completed scheduled sync for all services")
    return {"synced": len(services)}


@celery_app.task(name="app.worker.tasks.sync_single_service", base=AsyncTask, bind=True)
async def sync_single_service(self, service_id: str, force: bool = False):
    """
    Task to sync a single service.
    Can be triggered manually or by webhook.
    """
    print(f"Starting sync for service: {service_id}")

    await trigger_service_sync(
        service_id,
        sync_type="celery",
        force=force,
    )

    print(f"Completed sync for service: {service_id}")
    return {"service_id": service_id, "status": "completed"}


@celery_app.task(name="app.worker.tasks.cleanup_old_contexts", base=AsyncTask, bind=True)
async def cleanup_old_contexts(self, keep_versions: int = 5):
    """
    Cleanup old context versions, keeping only the latest N versions.
    Runs weekly.
    """
    print("Starting cleanup of old contexts")

    # TODO: Implement cleanup logic
    # For now, just a placeholder

    print("Completed cleanup of old contexts")
    return {"status": "completed"}
