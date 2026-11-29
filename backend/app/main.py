import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from app.config import settings
from app.db.init_db import init_models, seed_initial_data
from app.api.chat import router as chat_router, chat_endpoint, ingest_document
from app.api.admin import router as admin_router, admin_login, AdminLoginRequest
from app.api.user import router as user_router
from app.db.session import async_engine
from app.mcp.client import mcp_client

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("main")

frontend_dist = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist", "frontend", "browser"))

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing Rajasthan Administrative & Geographic Master system...")
    try:
        await init_models()
        await seed_initial_data()
        logger.info("Database and seeds ready.")
    except Exception as e:
        logger.warning(f"Startup DB check notice: {e}")
    yield
    logger.info("Shutting down database connection engine and MCP client...")
    try:
        await mcp_client.close()
    except Exception as e:
        logger.warning(f"MCP close notice: {e}")
    try:
        await async_engine.dispose()
    except Exception as e:
        logger.warning(f"Engine dispose notice: {e}")

app = FastAPI(
    title="Rajasthan Administrative & Geographic Master (finalairajmaster)",
    description="Full-stack AI-powered geographic and administrative master portal for Rajasthan",
    version="1.0.0",
    lifespan=lifespan
)

import os

# CORS configuration for frontend
_extra_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
_allowed_origins = [
    "http://localhost:4200",
    "http://127.0.0.1:4200",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    *_extra_origins,
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$|^https://[a-zA-Z0-9-]+\.vercel\.app$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# Include Routers
app.include_router(chat_router)
app.include_router(admin_router)
app.include_router(user_router)

# Mount direct root endpoints for /ingest, /chat, and /admin/login
app.post("/chat")(chat_endpoint)
app.post("/ingest")(ingest_document)
app.post("/admin/login")(admin_login)

@app.middleware("http")
async def spa_and_assets_middleware(request: Request, call_next):
    path = request.url.path.lstrip("/")
    # Never intercept backend API/docs/POST routes (GET /admin/login serves the Angular SPA)
    if path.startswith("api/") or path in ("docs", "openapi.json", "health", "redoc"):
        return await call_next(request)
    if request.method != "GET" and path in ("chat", "ingest", "admin/login"):
        return await call_next(request)

    # Check if this is an asset file in the built frontend
    if os.path.exists(frontend_dist):
        asset_file = os.path.join(frontend_dist, path)
        if path and os.path.isfile(asset_file):
            return FileResponse(asset_file)

        # Serve index.html for browser navigation (only when text/html is explicitly in Accept)
        accept = request.headers.get("accept", "")
        if "text/html" in accept and (path == "" or path.startswith("admin") or path.startswith("voice")):
            index_path = os.path.join(frontend_dist, "index.html")
            if os.path.isfile(index_path):
                return FileResponse(
                    index_path,
                    headers={
                        "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                        "Pragma": "no-cache",
                        "Expires": "0",
                    },
                )

    return await call_next(request)

@app.get("/")
async def root():
    return {
        "portal": "Rajasthan Administrative & Geographic Master (finalairajmaster)",
        "status": "online",
        "endpoints": {
            "chat": "/api/chat",
            "chat_stream": "/api/chat/stream",
            "capabilities": "/api/capabilities",
            "geo_search": "/api/geo/search",
            "mcp_status": "/api/mcp/status",
            "llm_status": "/api/llm/status",
            "admin_login": "/api/admin/login",
            "admin_llm_config": "/api/admin/llm-config",
            "admin_geo_stats": "/api/admin/geo-stats",
            "docs": "/docs"
        }
    }

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "support_phone": settings.SUPPORT_PHONE
    }
