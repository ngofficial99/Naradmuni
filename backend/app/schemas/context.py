from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime
from uuid import UUID


class ServiceContextBase(BaseModel):
    context_type: str = Field(..., description="Type of context: overview, api, model, config, etc.")
    content: str
    context_metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)


class ServiceContextCreate(ServiceContextBase):
    """Schema for creating service context"""
    service_id: UUID
    version: int = 1


class ServiceContextResponse(ServiceContextBase):
    """Schema for service context response"""
    id: UUID
    service_id: UUID
    line_count: int = 0
    version: int
    created_at: datetime

    class Config:
        from_attributes = True


class ContextQuery(BaseModel):
    """Schema for natural language context queries"""
    query: str = Field(..., min_length=1, description="Natural language query")
    service_name: Optional[str] = Field(None, description="Filter by specific service")
    context_types: Optional[List[str]] = Field(None, description="Filter by context types")
    limit: int = Field(5, ge=1, le=50, description="Max number of results")


class ContextQueryResponse(BaseModel):
    """Response for context queries"""
    answer: str
    sources: List[Dict[str, Any]]
    related_services: List[str]
