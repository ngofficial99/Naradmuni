from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime
from uuid import UUID


class UserBase(BaseModel):
    email: EmailStr
    username: str
    full_name: Optional[str] = None


class UserCreate(UserBase):
    password: str = Field(..., min_length=6)


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    password: Optional[str] = None


class UserResponse(UserBase):
    id: UUID
    is_active: bool
    github_username: Optional[str] = None
    github_connected_at: Optional[datetime] = None
    has_github_token: bool = False  # Don't expose the actual token
    has_anthropic_key: bool = False
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class GitHubIntegration(BaseModel):
    """Schema for GitHub integration setup"""
    github_token: str = Field(
        ...,
        description="GitHub Personal Access Token (PAT) - fine-grained or classic"
    )
    test_connection: bool = Field(
        default=True,
        description="Test the token before saving"
    )


class GitHubConnectionStatus(BaseModel):
    """Response for GitHub connection status"""
    connected: bool
    username: Optional[str] = None
    connected_at: Optional[datetime] = None
    scopes: Optional[list[str]] = None
    repo_access: Optional[str] = None  # "all", "public", "selected"
    test_result: Optional[dict] = None


class AnthropicIntegration(BaseModel):
    """Schema for Anthropic API key setup"""
    api_key: str = Field(
        ...,
        description="Anthropic API Key (starts with sk-ant-)"
    )
    test_connection: bool = Field(
        default=True,
        description="Test the key before saving"
    )


class IntegrationTestResult(BaseModel):
    """Result of testing an integration"""
    success: bool
    message: str
    details: Optional[dict] = None
