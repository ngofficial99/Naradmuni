"""
Chat Service - Handles streaming chat conversations about microservices
"""
import json
from typing import AsyncGenerator
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from anthropic import Anthropic

from app.core.config import settings
from app.db.models import Service, ServiceContext, APIEndpoint, ChatMessage


async def stream_chat_response(
    db: AsyncSession,
    session_id: UUID,
    user_message: str,
) -> AsyncGenerator[str, None]:
    """
    Stream chat response using Claude API.
    Yields Server-Sent Events formatted data.
    """

    anthropic_client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)

    # Get conversation history
    history_query = (
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at)
        .limit(10)  # Last 10 messages for context
    )
    history_result = await db.execute(history_query)
    history = history_result.scalars().all()

    # Get all service contexts for system prompt
    services_query = select(Service).limit(20)
    services_result = await db.execute(services_query)
    services = services_result.scalars().all()

    # Build system context
    system_context = f"""
You are a helpful assistant with knowledge about the Zeotap CDP microservices platform.

Available Services:
{chr(10).join([f"- {s.name}: {s.description or 'No description'}" for s in services])}

You can help developers by:
1. Explaining how services work
2. Showing API endpoints and their usage
3. Explaining authentication mechanisms
4. Showing dependencies between services
5. Providing code examples

Be concise and practical. Include code examples when relevant.
"""

    # Build conversation messages
    messages = []
    for msg in history[:-1]:  # Exclude the current message we just added
        messages.append({
            "role": msg.role,
            "content": msg.content,
        })

    messages.append({
        "role": "user",
        "content": user_message,
    })

    # Stream response
    full_response = ""
    context_used_data = {}

    try:
        with anthropic_client.messages.stream(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=2048,
            system=system_context,
            messages=messages,
        ) as stream:
            for text in stream.text_stream:
                full_response += text
                # Send SSE formatted chunk
                yield f"data: {json.dumps({'content': text, 'done': False})}\n\n"

        # Save assistant response to database
        assistant_message = ChatMessage(
            session_id=session_id,
            role="assistant",
            content=full_response,
            context_used_data=context_used_data,
        )
        db.add(assistant_message)
        await db.commit()

        # Send final chunk
        yield f"data: {json.dumps({'content': '', 'done': True, 'context_used_data': context_used_data})}\n\n"

    except Exception as e:
        error_message = f"Error: {str(e)}"
        yield f"data: {json.dumps({'content': error_message, 'done': True, 'error': True})}\n\n"
