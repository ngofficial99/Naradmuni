from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_

from app.db.base import get_db
from app.db.models import Service, ServiceDependency
from app.schemas.dependency import DependencyGraph

router = APIRouter()


@router.get("/{service_name}")
async def get_service_dependencies(
    service_name: str,
    db: AsyncSession = Depends(get_db),
):
    """Get all dependencies for a service (both incoming and outgoing)"""
    # Get service
    service_query = select(Service).where(Service.name == service_name)
    service_result = await db.execute(service_query)
    service = service_result.scalar_one_or_none()

    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Service '{service_name}' not found",
        )

    # Get outgoing dependencies (services this service depends on)
    outgoing_query = (
        select(ServiceDependency, Service)
        .join(Service, ServiceDependency.depends_on_service_id == Service.id)
        .where(ServiceDependency.service_id == service.id)
    )
    outgoing_result = await db.execute(outgoing_query)
    outgoing = outgoing_result.all()

    # Get incoming dependencies (services that depend on this service)
    incoming_query = (
        select(ServiceDependency, Service)
        .join(Service, ServiceDependency.service_id == Service.id)
        .where(ServiceDependency.depends_on_service_id == service.id)
    )
    incoming_result = await db.execute(incoming_query)
    incoming = incoming_result.all()

    return {
        "service": service_name,
        "outgoing_dependencies": [
            {
                "service": dep[1].name,
                "type": dep[0].dependency_type,
                "description": dep[0].description,
                "endpoints_used": dep[0].endpoints_used,
            }
            for dep in outgoing
        ],
        "incoming_dependencies": [
            {
                "service": dep[1].name,
                "type": dep[0].dependency_type,
                "description": dep[0].description,
                "endpoints_used": dep[0].endpoints_used,
            }
            for dep in incoming
        ],
    }


@router.get("/{service_name}/graph", response_model=DependencyGraph)
async def get_dependency_graph(
    service_name: str,
    depth: int = 2,
    db: AsyncSession = Depends(get_db),
):
    """
    Get dependency graph for a service up to a certain depth.
    Returns nodes and edges suitable for visualization.
    """
    # Get service
    service_query = select(Service).where(Service.name == service_name)
    service_result = await db.execute(service_query)
    service = service_result.scalar_one_or_none()

    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Service '{service_name}' not found",
        )

    # Build graph (simplified version - could be improved with recursive query)
    nodes = []
    edges = []
    visited = set()
    levels = {}

    async def traverse(svc_id: str, svc_name: str, current_depth: int):
        if current_depth > depth or svc_id in visited:
            return

        visited.add(svc_id)
        levels[svc_name] = current_depth

        # Add node
        nodes.append({
            "id": svc_id,
            "name": svc_name,
            "level": current_depth,
        })

        # Get dependencies
        deps_query = (
            select(ServiceDependency, Service)
            .join(Service, ServiceDependency.depends_on_service_id == Service.id)
            .where(ServiceDependency.service_id == svc_id)
        )
        deps_result = await db.execute(deps_query)
        deps = deps_result.all()

        for dep, dep_service in deps:
            edges.append({
                "from": svc_id,
                "to": str(dep_service.id),
                "type": dep.dependency_type,
            })

            if str(dep_service.id) not in visited:
                await traverse(str(dep_service.id), dep_service.name, current_depth + 1)

    await traverse(str(service.id), service.name, 0)

    return DependencyGraph(
        nodes=nodes,
        edges=edges,
        levels=levels,
    )
