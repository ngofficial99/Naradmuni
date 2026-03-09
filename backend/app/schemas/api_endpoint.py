from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime
from uuid import UUID


class APIEndpointBase(BaseModel):
    method: str = Field(..., description="HTTP method (GET, POST, etc.)")
    path: str = Field(..., description="Endpoint path")
    description: Optional[str] = None
    auth_required: bool = False
    auth_type: Optional[str] = None


class APIEndpointCreate(APIEndpointBase):
    """Schema for creating an API endpoint"""
    service_id: UUID
    request_schema: Optional[Dict[str, Any]] = None
    response_schema: Optional[Dict[str, Any]] = None
    example_request: Optional[Dict[str, Any]] = None
    example_response: Optional[Dict[str, Any]] = None


class APIEndpointResponse(APIEndpointBase):
    """Schema for API endpoint response"""
    id: UUID
    service_id: UUID
    request_schema: Optional[Dict[str, Any]] = None
    response_schema: Optional[Dict[str, Any]] = None
    example_request: Optional[Dict[str, Any]] = None
    example_response: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class APIEndpointQuery(BaseModel):
    """Schema for querying API endpoints"""
    service_name: Optional[str] = None
    method: Optional[str] = None
    search: Optional[str] = None
