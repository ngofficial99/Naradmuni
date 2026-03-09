from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID


class ServiceDependencyBase(BaseModel):
    dependency_type: str = Field(..., description="Type: api_call, event, database, etc.")
    description: Optional[str] = None
    endpoints_used: List[str] = Field(default_factory=list)


class ServiceDependencyCreate(ServiceDependencyBase):
    """Schema for creating a service dependency"""
    service_id: UUID
    depends_on_service_id: UUID


class ServiceDependencyResponse(ServiceDependencyBase):
    """Schema for service dependency response"""
    id: UUID
    service_id: UUID
    depends_on_service_id: UUID
    service_name: Optional[str] = None
    depends_on_service_name: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class DependencyGraph(BaseModel):
    """Schema for dependency graph"""
    nodes: List[Dict[str, Any]]
    edges: List[Dict[str, Any]]
    levels: Dict[str, int]  # Service depth in dependency tree
