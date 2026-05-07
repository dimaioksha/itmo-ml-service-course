from fastapi import APIRouter

from app.api.routes import admin, auth, billing, predictions, users

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(billing.router)
api_router.include_router(predictions.router)
api_router.include_router(admin.router)
