from fastapi import APIRouter
from app.api.v1.endpoints import services, contexts, chat, dependencies, webhooks, auth, account

api_router = APIRouter()

# Public routes
api_router.include_router(auth.router, prefix="/auth", tags=["authentication"])

# Protected routes (require authentication)
api_router.include_router(account.router, prefix="/account", tags=["account"])
api_router.include_router(services.router, prefix="/services", tags=["services"])
api_router.include_router(contexts.router, prefix="/contexts", tags=["contexts"])
api_router.include_router(chat.router, prefix="/chat", tags=["chat"])
api_router.include_router(dependencies.router, prefix="/dependencies", tags=["dependencies"])
api_router.include_router(webhooks.router, prefix="/webhooks", tags=["webhooks"])
