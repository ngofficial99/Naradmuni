from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List, Optional
from uuid import UUID
import logging

from app.db.base import get_db
from app.db.models import Service, SyncHistory, APIEndpoint, ServiceDependency, ServiceContext, User
from app.core.security import get_current_active_user
from app.schemas.service import (
    ServiceCreate,
    ServiceUpdate,
    ServiceResponse,
    ServiceDetail,
    ServiceList,
    SyncTrigger,
)
from app.services.sync_service import trigger_service_sync

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/", response_model=ServiceList)
async def list_services(
    page: int = 1,
    page_size: int = 50,
    search: Optional[str] = None,
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """List all services with pagination and filtering"""
    query = select(Service)

    if search:
        query = query.where(Service.name.ilike(f"%{search}%"))

    if status:
        query = query.where(Service.status == status)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)

    # Get paginated results
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    services = result.scalars().all()

    return ServiceList(
        services=services,
        total=total or 0,
        page=page,
        page_size=page_size,
    )


@router.get("/{service_name}", response_model=ServiceDetail)
async def get_service(
    service_name: str,
    db: AsyncSession = Depends(get_db),
):
    """Get service details by name"""
    query = select(Service).where(Service.name == service_name)
    result = await db.execute(query)
    service = result.scalar_one_or_none()

    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Service '{service_name}' not found",
        )

    # Get counts
    api_count = await db.scalar(
        select(func.count()).where(APIEndpoint.service_id == service.id)
    )
    dependency_count = await db.scalar(
        select(func.count()).where(ServiceDependency.service_id == service.id)
    )
    context_count = await db.scalar(
        select(func.count()).where(ServiceContext.service_id == service.id)
    )

    # Get last sync status
    last_sync = await db.execute(
        select(SyncHistory)
        .where(SyncHistory.service_id == service.id)
        .order_by(SyncHistory.synced_at.desc())
        .limit(1)
    )
    last_sync_record = last_sync.scalar_one_or_none()

    return ServiceDetail(
        **service.__dict__,
        api_count=api_count or 0,
        dependency_count=dependency_count or 0,
        context_count=context_count or 0,
        last_sync_status=last_sync_record.status if last_sync_record else None,
    )


@router.post("/", response_model=ServiceResponse, status_code=status.HTTP_201_CREATED)
async def create_service(
    service_data: ServiceCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new service and trigger initial sync"""
    # Check if service already exists
    existing = await db.execute(
        select(Service).where(Service.name == service_data.name)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Service '{service_data.name}' already exists",
        )

    # Create service
    service = Service(**service_data.model_dump())
    db.add(service)
    await db.commit()
    await db.refresh(service)

    # Trigger initial sync in background
    logger.info(
        "Queueing initial sync for service=%s service_id=%s user_id=%s",
        service.name,
        service.id,
        current_user.id,
    )
    background_tasks.add_task(
        trigger_service_sync,
        str(service.id),
        sync_type="manual",
        user_id=str(current_user.id),
    )

    return service


@router.patch("/{service_name}", response_model=ServiceResponse)
async def update_service(
    service_name: str,
    service_data: ServiceUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update service details"""
    query = select(Service).where(Service.name == service_name)
    result = await db.execute(query)
    service = result.scalar_one_or_none()

    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Service '{service_name}' not found",
        )

    # Update fields
    update_data = service_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(service, field, value)

    await db.commit()
    await db.refresh(service)

    return service


@router.delete("/{service_name}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_service(
    service_name: str,
    db: AsyncSession = Depends(get_db),
):
    """Delete a service and all its data"""
    query = select(Service).where(Service.name == service_name)
    result = await db.execute(query)
    service = result.scalar_one_or_none()

    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Service '{service_name}' not found",
        )

    await db.delete(service)
    await db.commit()


@router.post("/{service_name}/sync", status_code=status.HTTP_202_ACCEPTED)
async def trigger_sync(
    service_name: str,
    sync_data: SyncTrigger,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Trigger a manual sync for a service"""
    logger.info(
        "Manual sync request received for service=%s user_id=%s force=%s",
        service_name,
        current_user.id,
        sync_data.force,
    )
    query = select(Service).where(Service.name == service_name)
    result = await db.execute(query)
    service = result.scalar_one_or_none()

    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Service '{service_name}' not found",
        )

    # Trigger sync in background
    logger.info(
        "Queueing manual sync for service=%s service_id=%s user_id=%s",
        service.name,
        service.id,
        current_user.id,
    )
    background_tasks.add_task(
        trigger_service_sync,
        str(service.id),
        sync_type="manual",
        force=sync_data.force,
        user_id=str(current_user.id),
    )

    return {"message": f"Sync triggered for service '{service_name}'"}


@router.get("/{service_name}/apis")
async def get_service_apis(
    service_name: str,
    db: AsyncSession = Depends(get_db),
):
    """Get all API endpoints for a service"""
    query = select(Service).where(Service.name == service_name)
    result = await db.execute(query)
    service = result.scalar_one_or_none()

    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Service '{service_name}' not found",
        )

    apis = await db.execute(
        select(APIEndpoint).where(APIEndpoint.service_id == service.id)
    )

    return apis.scalars().all()


@router.get("/{service_name}/sync-history")
async def get_sync_history(
    service_name: str,
    limit: int = 10,
    db: AsyncSession = Depends(get_db),
):
    """Get sync history for a service"""
    query = select(Service).where(Service.name == service_name)
    result = await db.execute(query)
    service = result.scalar_one_or_none()

    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Service '{service_name}' not found",
        )

    history = await db.execute(
        select(SyncHistory)
        .where(SyncHistory.service_id == service.id)
        .order_by(SyncHistory.synced_at.desc())
        .limit(limit)
    )

    return history.scalars().all()
