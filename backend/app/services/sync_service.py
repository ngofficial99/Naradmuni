"""
Service for syncing repositories and extracting context.
This module handles the core logic of analyzing codebases.
"""
import asyncio
from typing import Optional
from uuid import UUID
from datetime import datetime
import logging

from app.db.base import AsyncSessionLocal
from app.db.models import Service, SyncHistory, User
from app.core.encryption import decrypt_token
from sqlalchemy import select

logger = logging.getLogger(__name__)


async def trigger_service_sync(
    service_id: str,
    sync_type: str = "manual",
    force: bool = False,
    commit_sha: Optional[str] = None,
    user_id: Optional[str] = None,
):
    """
    Trigger a sync for a service. This function is called from:
    - Manual API trigger
    - Scheduled Celery task
    - GitHub webhook

    Args:
        service_id: UUID of the service to sync
        sync_type: Type of sync (manual, scheduled, webhook)
        force: Force sync even if no changes detected
        commit_sha: Specific commit to sync (from webhook)
        user_id: User UUID to resolve per-user GitHub/Anthropic credentials
    """
    async with AsyncSessionLocal() as db:
        service = None  # type: Optional[Service]
        sync_record = None  # type: Optional[SyncHistory]
        try:
            # Get service
            query = select(Service).where(Service.id == UUID(service_id))
            result = await db.execute(query)
            service = result.scalar_one_or_none()

            if not service:
                logger.error("Sync requested for missing service_id=%s", service_id)
                return

            # Create sync history record
            sync_record = SyncHistory(
                service_id=service.id,
                commit_sha=commit_sha,
                sync_type=sync_type,
                status="in_progress",
            )
            db.add(sync_record)
            await db.commit()
            await db.refresh(sync_record)

            logger.info(
                "Sync started sync_id=%s service=%s service_id=%s sync_type=%s force=%s user_id=%s",
                sync_record.id,
                service.name,
                service.id,
                sync_type,
                force,
                user_id,
            )

            # Resolve credentials from the triggering user when available.
            # Fallback to env-level tokens configured in settings.
            user = None  # type: Optional[User]
            if user_id:
                try:
                    user_result = await db.execute(
                        select(User).where(User.id == UUID(user_id))
                    )
                    user = user_result.scalar_one_or_none()
                except Exception:
                    logger.warning("Invalid user_id passed to sync: %s", user_id)

            github_token = None
            anthropic_key = None

            if user and user.github_token:
                github_token = decrypt_token(user.github_token)

            if user and user.anthropic_api_key:
                anthropic_key = decrypt_token(user.anthropic_api_key)

            logger.info(
                "Sync credentials resolved service=%s github_token_source=%s anthropic_key_source=%s",
                service.name,
                "user" if github_token else "env",
                "user" if anthropic_key else "env",
            )

            # Extract context using user's credentials
            from app.services.context_extractor import extract_service_context

            # Determine if this is the first sync (no limits) or re-sync
            is_first_sync = service.last_synced_at is None

            context_data = await extract_service_context(
                service_id=str(service.id),
                repository_url=service.repository_url,
                force=force,
                github_token=github_token,
                anthropic_api_key=anthropic_key,
                is_first_sync=is_first_sync,
            )

            # Update sync record
            sync_record.status = "success"
            sync_record.commit_sha = context_data.get("commit_sha")
            sync_record.changes_detected = context_data.get("changes", {})

            # Update service
            service.last_synced_at = datetime.utcnow()
            service.last_commit_sha = context_data.get("commit_sha")
            if context_data.get("tech_stack"):
                service.tech_stack = context_data["tech_stack"]

            await db.commit()

            logger.info(
                "Sync completed sync_id=%s service=%s commit_sha=%s files_analyzed=%s changes=%s",
                sync_record.id,
                service.name,
                context_data.get("commit_sha"),
                context_data.get("files_analyzed"),
                context_data.get("changes"),
            )

        except Exception as e:
            # Update sync record with error
            if sync_record:
                sync_record.status = "failed"
                sync_record.error_message = str(e)
                await db.commit()

            service_name = service.name if service else service_id
            logger.exception("Sync failed for service=%s error=%s", service_name, str(e))
            raise
