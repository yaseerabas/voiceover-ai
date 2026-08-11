"""API v1 router."""
from fastapi import APIRouter

from app.api.v1 import generations, voices

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(generations.router)
api_router.include_router(voices.router)
