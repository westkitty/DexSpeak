"""
Health Check Routes
===================
Basic health and status endpoints.
"""

from fastapi import APIRouter

router = APIRouter()


@router.get("/ping")
async def ping():
    """Simple ping endpoint for connectivity check."""
    return {"pong": True}
