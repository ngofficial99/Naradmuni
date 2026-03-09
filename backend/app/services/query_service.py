"""
Query Service - Handles natural language queries about service contexts
"""
from typing import Dict, Any, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from anthropic import Anthropic

from app.core.config import settings
from app.db.models import Service, ServiceContext, APIEndpoint
from app.schemas.context import ContextQuery, ContextQueryResponse


class ContextQueryService:
    """Service for querying context using natural language"""

    def __init__(self):
        self.anthropic_client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)

    async def search_relevant_contexts(
        self,
        db: AsyncSession,
        query: str,
        service_name: Optional[str] = None,
        context_types: Optional[List[str]] = None,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """Search for relevant contexts based on query"""

        # Build query
        stmt = select(ServiceContext, Service).join(
            Service, ServiceContext.service_id == Service.id
        )

        if service_name:
            stmt = stmt.where(Service.name == service_name)

        if context_types:
            stmt = stmt.where(ServiceContext.context_type.in_(context_types))

        # Execute query
        result = await db.execute(stmt.limit(limit))
        contexts = result.all()

        return [
            {
                "service_name": service.name,
                "context_type": context.context_type,
                "content": context.content,
                "metadata": context.context_metadata,
            }
            for context, service in contexts
        ]

    async def search_api_endpoints(
        self,
        db: AsyncSession,
        query: str,
        service_name: Optional[str] = None,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """Search for relevant API endpoints"""

        stmt = select(APIEndpoint, Service).join(
            Service, APIEndpoint.service_id == Service.id
        )

        if service_name:
            stmt = stmt.where(Service.name == service_name)

        # Simple text search in path and description
        stmt = stmt.where(
            or_(
                APIEndpoint.path.ilike(f"%{query}%"),
                APIEndpoint.description.ilike(f"%{query}%"),
            )
        )

        result = await db.execute(stmt.limit(limit))
        endpoints = result.all()

        return [
            {
                "service_name": service.name,
                "method": endpoint.method,
                "path": endpoint.path,
                "description": endpoint.description,
                "auth_required": endpoint.auth_required,
                "auth_type": endpoint.auth_type,
                "request_schema": endpoint.request_schema,
                "response_schema": endpoint.response_schema,
                "example_request": endpoint.example_request,
                "example_response": endpoint.example_response,
            }
            for endpoint, service in endpoints
        ]

    async def answer_with_claude(
        self,
        query: str,
        contexts: List[Dict[str, Any]],
        api_endpoints: List[Dict[str, Any]],
    ) -> ContextQueryResponse:
        """Use Claude to generate natural language answer from context"""

        # Prepare context for Claude
        context_text = "\n\n".join([
            f"Service: {c['service_name']}\nType: {c['context_type']}\nContent: {c['content']}"
            for c in contexts
        ])

        api_text = "\n\n".join([
            f"Service: {a['service_name']}\n{a['method']} {a['path']}\n"
            f"Description: {a['description']}\n"
            f"Auth: {a['auth_type'] if a['auth_required'] else 'None'}\n"
            f"Request: {a.get('request_schema', 'N/A')}\n"
            f"Response: {a.get('response_schema', 'N/A')}"
            for a in api_endpoints
        ])

        prompt = f"""
You are a helpful assistant that answers questions about microservices in the Zeotap CDP platform.

User Question: {query}

Available Service Contexts:
{context_text}

Available API Endpoints:
{api_text}

Please provide a clear, concise answer to the user's question. Include:
1. Direct answer to their question
2. Relevant code examples or API calls if applicable
3. Any important authentication or configuration details
4. Which services are involved

If you don't have enough information, say so clearly.
"""

        try:
            message = self.anthropic_client.messages.create(
                model=settings.ANTHROPIC_MODEL,
                max_tokens=2048,
                messages=[{"role": "user", "content": prompt}]
            )

            answer = message.content[0].text

            # Extract related services
            related_services = list(set([c["service_name"] for c in contexts] + [a["service_name"] for a in api_endpoints]))

            # Prepare sources
            sources = [
                {
                    "type": "context",
                    "service": c["service_name"],
                    "context_type": c["context_type"],
                }
                for c in contexts
            ] + [
                {
                    "type": "api",
                    "service": a["service_name"],
                    "endpoint": f"{a['method']} {a['path']}",
                }
                for a in api_endpoints
            ]

            return ContextQueryResponse(
                answer=answer,
                sources=sources,
                related_services=related_services,
            )

        except Exception as e:
            return ContextQueryResponse(
                answer=f"Error generating answer: {str(e)}",
                sources=[],
                related_services=[],
            )


async def query_context(db: AsyncSession, query_data: ContextQuery) -> ContextQueryResponse:
    """Main function to handle context queries"""

    service = ContextQueryService()

    # Search for relevant contexts
    contexts = await service.search_relevant_contexts(
        db,
        query_data.query,
        service_name=query_data.service_name,
        context_types=query_data.context_types,
        limit=query_data.limit,
    )

    # Search for relevant API endpoints
    api_endpoints = await service.search_api_endpoints(
        db,
        query_data.query,
        service_name=query_data.service_name,
        limit=query_data.limit,
    )

    # Generate answer with Claude
    return await service.answer_with_claude(
        query_data.query,
        contexts,
        api_endpoints,
    )
