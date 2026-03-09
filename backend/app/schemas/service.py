from pydantic import BaseModel, Field, HttpUrl
from typing import Optional, Dict, Any, List
from datetime import datetime
from uuid import UUID


class ServiceBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    repository_url: str = Field(..., description="GitHub repository URL")
    description: Optional[str] = None
    user_description: Optional[str] = Field(
        None,
        description="User-provided description to help Claude better understand the service"
    )
    tech_stack: Optional[Dict[str, Any]] = Field(default_factory=dict)
    team_owner: Optional[str] = None
    sync_frequency: str = Field(
        default="daily",
        description="How often to check for updates: hourly, daily, weekly, manual"
    )


class ServiceCreate(ServiceBase):
    """Schema for creating a new service"""
    pass


class ServiceUpdate(BaseModel):
    """Schema for updating a service"""
    description: Optional[str] = None
    user_description: Optional[str] = None
    tech_stack: Optional[Dict[str, Any]] = None
    team_owner: Optional[str] = None
    status: Optional[str] = None
    sync_frequency: Optional[str] = None


class ServiceResponse(ServiceBase):
    """Basic service response"""
    id: UUID
    status: str
    last_synced_at: Optional[datetime] = None
    last_commit_sha: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ServiceDetail(ServiceResponse):
    """Detailed service response with relationships"""
    api_count: int = 0
    dependency_count: int = 0
    context_count: int = 0
    last_sync_status: Optional[str] = None
    context_line_counts: Dict[str, int] = Field(default_factory=dict)  # Track line counts per context type


class ServiceList(BaseModel):
    """Paginated list of services"""
    services: List[ServiceResponse]
    total: int
    page: int
    page_size: int


class SyncTrigger(BaseModel):
    """Schema for triggering a manual sync"""
    force: bool = False
    analyze_dependencies: bool = True
