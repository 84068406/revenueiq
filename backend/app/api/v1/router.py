from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import admin, analytics, auth, cleaning, datasets, intelligence, transactions

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(datasets.router)
api_router.include_router(cleaning.router)
api_router.include_router(analytics.router)
api_router.include_router(transactions.router)
api_router.include_router(intelligence.router)
api_router.include_router(admin.router)
