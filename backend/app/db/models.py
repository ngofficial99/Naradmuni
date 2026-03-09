from sqlalchemy import Column, String, Text, Integer, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
from .base import Base


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255))
    is_active = Column(Boolean, default=True)
    is_superuser = Column(Boolean, default=False)

    # GitHub Integration
    github_token = Column(String(500), nullable=True)  # Encrypted GitHub PAT
    github_username = Column(String(255), nullable=True)
    github_connected_at = Column(DateTime(timezone=True), nullable=True)

    # Anthropic Integration (optional - for personalized usage)
    anthropic_api_key = Column(String(500), nullable=True)  # Encrypted

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Service(Base):
    __tablename__ = "services"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), unique=True, nullable=False, index=True)
    repository_url = Column(String(500), nullable=False)
    description = Column(Text)
    user_description = Column(Text)  # User-provided description for better context
    tech_stack = Column(JSONB, default={})
    team_owner = Column(String(255))
    status = Column(String(50), default="active")
    sync_frequency = Column(String(50), default="daily")  # hourly, daily, weekly, manual
    last_synced_at = Column(DateTime(timezone=True))
    last_commit_sha = Column(String(40))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    contexts = relationship("ServiceContext", back_populates="service", cascade="all, delete-orphan")
    api_endpoints = relationship("APIEndpoint", back_populates="service", cascade="all, delete-orphan")
    dependencies = relationship("ServiceDependency", foreign_keys="ServiceDependency.service_id", back_populates="service")
    sync_history = relationship("SyncHistory", back_populates="service", cascade="all, delete-orphan")


class ServiceContext(Base):
    __tablename__ = "service_contexts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    service_id = Column(UUID(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True)
    context_type = Column(String(100))  # 'overview', 'api', 'model', 'auth', 'dependencies', etc.
    content = Column(Text)
    context_metadata = Column(JSONB, default={})  # Renamed from 'metadata' to avoid SQLAlchemy conflict
    line_count = Column(Integer, default=0)  # Track line count to ensure <= 250
    version = Column(Integer, default=1)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    service = relationship("Service", back_populates="contexts")


class APIEndpoint(Base):
    __tablename__ = "api_endpoints"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    service_id = Column(UUID(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True)
    method = Column(String(10))  # GET, POST, etc.
    path = Column(String(500))
    description = Column(Text)
    request_schema = Column(JSONB)
    response_schema = Column(JSONB)
    auth_required = Column(Boolean, default=False)
    auth_type = Column(String(100))
    example_request = Column(JSONB)
    example_response = Column(JSONB)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    service = relationship("Service", back_populates="api_endpoints")


class ServiceDependency(Base):
    __tablename__ = "service_dependencies"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    service_id = Column(UUID(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True)
    depends_on_service_id = Column(UUID(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False)
    dependency_type = Column(String(100))  # 'api_call', 'event', 'database', etc.
    description = Column(Text)
    endpoints_used = Column(JSONB, default=[])
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    service = relationship("Service", foreign_keys=[service_id], back_populates="dependencies")
    depends_on_service = relationship("Service", foreign_keys=[depends_on_service_id])


class DataFlow(Base):
    __tablename__ = "data_flows"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    flow_name = Column(String(255), nullable=False)
    description = Column(Text)
    services_involved = Column(JSONB, default=[])  # Array of service IDs
    flow_diagram = Column(Text)  # Mermaid diagram or similar
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class SyncHistory(Base):
    __tablename__ = "sync_history"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    service_id = Column(UUID(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True)
    commit_sha = Column(String(40))
    sync_type = Column(String(50))  # 'scheduled', 'webhook', 'manual'
    status = Column(String(50))  # 'success', 'failed', 'in_progress'
    changes_detected = Column(JSONB, default={})
    error_message = Column(Text)
    synced_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    service = relationship("Service", back_populates="sync_history")


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"))
    selected_service_id = Column(UUID(as_uuid=True), ForeignKey("services.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    user = relationship("User")
    selected_service = relationship("Service")
    messages = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(UUID(as_uuid=True), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False)
    role = Column(String(50))  # 'user', 'assistant'
    content = Column(Text)
    context_used_data = Column(JSONB, default={})  # Services/APIs referenced (renamed from context_used)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    session = relationship("ChatSession", back_populates="messages")
