"""FastAPI application entry point."""

import logging
import os
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from app.config import get_settings

app = FastAPI(
    title="Radiology Smart Clinical Notes API",
    description="Voice-to-report conversion with template auto-population and AI impression generation",
    version="0.1.0",
)

settings = get_settings()

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", include_in_schema=False)
async def root() -> RedirectResponse:
    """Redirect root to API documentation."""
    return RedirectResponse(url="/docs")


@app.get("/health", tags=["Health"])
async def health_check() -> dict[str, str]:
    """Health check endpoint for load balancers and readiness probes."""
    return {"status": "ok", "service": "radiology-api"}


# API routers
from app.api.reports import router as reports_router
from app.api.templates import router as templates_router
from app.api.voice import router as voice_router
from app.auth import auth_router

app.include_router(auth_router, prefix="/api")
app.include_router(templates_router, prefix="/api")
app.include_router(reports_router, prefix="/api")
app.include_router(voice_router, prefix="/api")

# WebSocket (path per architecture: /ws/voice/{session_id})
from app.api.voice import websocket_voice

app.websocket("/ws/voice/{session_id}")(websocket_voice)

# Optional: mount the external dashboard app (backend/radiology_app) under /dashboard-api
logger = logging.getLogger(__name__)
DASHBOARD_APP_PATH = Path(os.getenv("DASHBOARD_APP_PATH", r"D:\Radiology Backend\radiology-intelligence-main\backend\radiology_app"))
if DASHBOARD_APP_PATH.exists():
    env_path = DASHBOARD_APP_PATH / ".env"
    if env_path.exists():
        try:
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip("\"").strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to load dashboard .env: %s", exc)
    sys.path.insert(0, str(DASHBOARD_APP_PATH))
    try:
        from unified_api import app as dashboard_app

        app.mount("/dashboard-api", dashboard_app)
        logger.info("Mounted dashboard app from %s", DASHBOARD_APP_PATH)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Dashboard app not mounted: %s", exc)
else:
    logger.warning("Dashboard app path does not exist: %s", DASHBOARD_APP_PATH)
