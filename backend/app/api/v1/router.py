from __future__ import annotations

from fastapi import APIRouter

from app.agreements.router import router as agreements_router
from app.api.v1 import admin, auth, chat, dashboard, documents, health

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(documents.router)
api_router.include_router(chat.router)
api_router.include_router(agreements_router)
api_router.include_router(dashboard.router)
api_router.include_router(admin.router)
