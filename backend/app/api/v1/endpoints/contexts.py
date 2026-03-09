from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.base import get_db
from app.db.models import Service, ServiceContext
from app.schemas.context import (
    ServiceContextResponse,
    ContextQuery,
    ContextQueryResponse,
)
from app.services.query_service import query_context

router = APIRouter()


@router.get("/{service_name}", response_model=List[ServiceContextResponse])
async def get_service_contexts(
    service_name: str,
    context_type: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Get all contexts for a service"""
    # Get service
    service_query = select(Service).where(Service.name == service_name)
    service_result = await db.execute(service_query)
    service = service_result.scalar_one_or_none()

    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Service '{service_name}' not found",
        )

    # Get contexts
    query = select(ServiceContext).where(ServiceContext.service_id == service.id)

    if context_type:
        query = query.where(ServiceContext.context_type == context_type)

    result = await db.execute(query.order_by(ServiceContext.created_at.desc()))
    return result.scalars().all()


@router.post("/query", response_model=ContextQueryResponse)
async def query_contexts(
    query_data: ContextQuery,
    db: AsyncSession = Depends(get_db),
):
    """
    Query contexts using natural language.

    This uses Claude to search through all service contexts and return relevant information.
    """
    return await query_context(db, query_data)


@router.get("/{service_name}/latest")
async def get_latest_context(
    service_name: str,
    context_type: str = "overview",
    db: AsyncSession = Depends(get_db),
):
    """Get the latest context of a specific type for a service"""
    # Get service
    service_query = select(Service).where(Service.name == service_name)
    service_result = await db.execute(service_query)
    service = service_result.scalar_one_or_none()

    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Service '{service_name}' not found",
        )

    # Get latest context
    query = (
        select(ServiceContext)
        .where(ServiceContext.service_id == service.id)
        .where(ServiceContext.context_type == context_type)
        .order_by(ServiceContext.created_at.desc())
        .limit(1)
    )

    result = await db.execute(query)
    context = result.scalar_one_or_none()

    if not context:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No {context_type} context found for service '{service_name}'",
        )

    return context
