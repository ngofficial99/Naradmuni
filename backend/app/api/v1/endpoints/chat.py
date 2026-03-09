from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID
from anthropic import Anthropic

from app.db.base import get_db
from app.db.models import ChatSession, ChatMessage, Service, ServiceContext
from app.schemas.chat import (
    ChatMessageCreate,
    ChatMessageResponse,
    ChatSessionResponse,
)
from app.services.chat_service import stream_chat_response
from app.core.config import settings

router = APIRouter()


@router.post("/sessions", response_model=ChatSessionResponse, status_code=status.HTTP_201_CREATED)
async def create_chat_session(
    user_id: Optional[UUID] = None,
    db: AsyncSession = Depends(get_db),
):
    """Create a new chat session"""
    session = ChatSession(user_id=user_id)
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


@router.get("/sessions/{session_id}", response_model=ChatSessionResponse)
async def get_chat_session(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get a chat session with all messages"""
    query = select(ChatSession).where(ChatSession.id == session_id)
    result = await db.execute(query)
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{session_id}' not found",
        )

    # Get messages
    messages_query = (
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at)
    )
    messages_result = await db.execute(messages_query)
    messages = messages_result.scalars().all()

    return ChatSessionResponse(
        id=session.id,
        user_id=str(session.user_id) if session.user_id else None,
        created_at=session.created_at,
        messages=messages,
    )


@router.post("/message", response_model=ChatMessageResponse)
async def send_message(
    message_data: ChatMessageCreate,
    db: AsyncSession = Depends(get_db),
):
    """Send a message and get AI response using service contexts"""
    # Create or get session
    session_id = message_data.session_id
    if not session_id:
        session = ChatSession()
        db.add(session)
        await db.commit()
        await db.refresh(session)
        session_id = session.id

    # Save user message
    user_message = ChatMessage(
        session_id=session_id,
        role="user",
        content=message_data.content,
    )
    db.add(user_message)
    await db.commit()

    # Gather relevant contexts
    context_text = ""
    context_info = {}

    if message_data.service_name:
        # Get specific service contexts
        svc_query = select(Service).where(Service.name == message_data.service_name)
        svc_result = await db.execute(svc_query)
        service = svc_result.scalar_one_or_none()

        if service:
            ctx_query = select(ServiceContext).where(
                ServiceContext.service_id == service.id
            ).order_by(ServiceContext.created_at.desc())
            ctx_result = await db.execute(ctx_query)
            contexts = ctx_result.scalars().all()

            for ctx in contexts:
                context_text += f"\n\n## {service.name} - {ctx.context_type}\n{ctx.content}"
                context_info[f"{service.name}/{ctx.context_type}"] = True
    else:
        # Get all service contexts
        ctx_query = (
            select(ServiceContext, Service)
            .join(Service, ServiceContext.service_id == Service.id)
            .order_by(ServiceContext.created_at.desc())
            .limit(20)
        )
        ctx_result = await db.execute(ctx_query)
        rows = ctx_result.all()

        for ctx, service in rows:
            context_text += f"\n\n## {service.name} - {ctx.context_type}\n{ctx.content}"
            context_info[f"{service.name}/{ctx.context_type}"] = True

    # Generate AI response
    try:
        anthropic_client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)

        system_prompt = f"""You are a helpful assistant with knowledge about microservices.
You help developers understand service architectures, APIs, dependencies, and configurations.
Be concise and practical. Include code examples when relevant.

Available Context:
{context_text if context_text else "No service contexts available yet. Tell the user to sync their services first."}
"""

        response = anthropic_client.messages.create(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=2048,
            system=system_prompt,
            messages=[{"role": "user", "content": message_data.content}],
        )

        ai_content = response.content[0].text
    except Exception as e:
        ai_content = f"Error generating response: {str(e)}"

    # Save assistant message
    assistant_message = ChatMessage(
        session_id=session_id,
        role="assistant",
        content=ai_content,
        context_used_data=context_info,
    )
    db.add(assistant_message)
    await db.commit()
    await db.refresh(assistant_message)

    return assistant_message


@router.post("/stream")
async def stream_message(
    message_data: ChatMessageCreate,
    db: AsyncSession = Depends(get_db),
):
    """Send a message and stream the response"""
    # Create or get session
    session_id = message_data.session_id
    if not session_id:
        session = ChatSession()
        db.add(session)
        await db.commit()
        await db.refresh(session)
        session_id = session.id

    # Save user message
    user_message = ChatMessage(
        session_id=session_id,
        role="user",
        content=message_data.content,
    )
    db.add(user_message)
    await db.commit()

    # Stream response
    return StreamingResponse(
        stream_chat_response(db, session_id, message_data.content),
        media_type="text/event-stream",
    )
