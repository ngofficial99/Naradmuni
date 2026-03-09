from fastapi import APIRouter, Request, HTTPException, status, BackgroundTasks, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import hmac
import hashlib

from app.core.config import settings
from app.db.base import get_db
from app.db.models import Service
from app.services.sync_service import trigger_service_sync

router = APIRouter()


def verify_github_signature(payload_body: bytes, signature_header: str) -> bool:
    """Verify GitHub webhook signature"""
    if not settings.GITHUB_WEBHOOK_SECRET:
        return True  # Skip verification if no secret is set

    hash_object = hmac.new(
        settings.GITHUB_WEBHOOK_SECRET.encode('utf-8'),
        msg=payload_body,
        digestmod=hashlib.sha256
    )
    expected_signature = "sha256=" + hash_object.hexdigest()
    return hmac.compare_digest(expected_signature, signature_header)


@router.post("/github")
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Handle GitHub webhook events for repository push events.
    Triggers sync when code is merged to develop branch.
    """
    # Verify signature
    signature = request.headers.get("X-Hub-Signature-256", "")
    payload_body = await request.body()

    if not verify_github_signature(payload_body, signature):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid signature",
        )

    # Parse payload
    payload = await request.json()
    event_type = request.headers.get("X-GitHub-Event")

    # Only handle push events to develop branch
    if event_type != "push":
        return {"message": "Event ignored (not a push event)"}

    ref = payload.get("ref", "")
    if not ref.endswith("/develop") and not ref.endswith("/main"):
        return {"message": f"Event ignored (not develop/main branch): {ref}"}

    # Get repository info
    repository = payload.get("repository", {})
    repo_url = repository.get("html_url")

    if not repo_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Repository URL not found in payload",
        )

    # Find service by repository URL
    query = select(Service).where(Service.repository_url == repo_url)
    result = await db.execute(query)
    service = result.scalar_one_or_none()

    if not service:
        return {
            "message": f"Service not found for repository: {repo_url}",
            "note": "You may need to onboard this service first",
        }

    # Get commit info
    head_commit = payload.get("head_commit", {})
    commit_sha = head_commit.get("id")

    # Trigger sync in background
    background_tasks.add_task(
        trigger_service_sync,
        str(service.id),
        sync_type="webhook",
        commit_sha=commit_sha,
    )

    return {
        "message": f"Sync triggered for service: {service.name}",
        "commit": commit_sha,
    }


@router.get("/github/setup")
async def github_webhook_setup():
    """
    Returns instructions for setting up GitHub webhooks.
    """
    webhook_url = f"{settings.API_V1_STR}/webhooks/github"

    return {
        "instructions": [
            "1. Go to your GitHub repository settings",
            "2. Navigate to Webhooks section",
            "3. Click 'Add webhook'",
            f"4. Set Payload URL to: {webhook_url}",
            "5. Set Content type to: application/json",
            f"6. Set Secret to your GITHUB_WEBHOOK_SECRET",
            "7. Select 'Just the push event'",
            "8. Click 'Add webhook'",
        ],
        "webhook_url": webhook_url,
        "events": ["push"],
        "branches": ["develop", "main"],
    }
