# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""EulerFlow Web API - FastAPI application entry point."""

import sys
from contextlib import asynccontextmanager
from pathlib import Path

import dotenv
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

# Add parent directory for EulerFlow imports
sys.path.insert(0, str(Path(__file__).parent.parent))

# Load environment variables
dotenv.load_dotenv(Path(__file__).resolve().parents[1] / '.env')

from .api.dependencies import init_dependencies  # noqa: E402
from .api.routes import configs, health, tasks, uploads  # noqa: E402
from .core.config import config  # noqa: E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    config.sessions_dir.mkdir(parents=True, exist_ok=True)
    config.uploads_dir.mkdir(parents=True, exist_ok=True)
    config.logs_dir.mkdir(parents=True, exist_ok=True)
    init_dependencies()

    # Reset tasks stuck in running/pending state from a previous server process
    from .core.session_manager import SessionManager

    _session_manager = SessionManager(config.sessions_dir)
    stuck_tasks, _ = _session_manager.list_tasks(page=1, page_size=1000)
    for task in stuck_tasks:
        if task.status in ("running", "pending"):
            _session_manager.update_task(
                task.id,
                {
                    "status": "failed",
                    "error_message": "Server restarted — task was interrupted",
                },
            )

    yield
    # Shutdown - cleanup if needed


app = FastAPI(
    title="EulerFlow API",
    description="Local EulerFlow research workspace",
    version="1.0.0",
    lifespan=lifespan,
)

@app.middleware('http')
async def local_requests(request: Request, call_next):
    host = request.url.hostname
    origin = request.headers.get('origin')
    allowed = {'http://localhost:5173', 'http://127.0.0.1:5173',
               f'http://localhost:{config.port}', f'http://127.0.0.1:{config.port}'}
    if (host not in {'localhost', '127.0.0.1'}
            or (origin is not None and origin not in allowed)
            or request.headers.get('sec-fetch-site') == 'cross-site'):
        return JSONResponse({'detail': 'Local workspace requests only'}, status_code=403)
    return await call_next(request)


@app.exception_handler(ValueError)
async def invalid_resource(request: Request, error: ValueError):
    return JSONResponse({'detail': 'Resource unavailable'}, status_code=404)


# CORS middleware for frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",  # Vite dev server
        "http://127.0.0.1:5173",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(health.router)
app.include_router(tasks.router)
app.include_router(configs.router)
app.include_router(uploads.router)

# Serve static files (built frontend) if directory exists
static_dir = Path(__file__).parent / "frontend" / "dist"
if static_dir.exists() and any(static_dir.iterdir()):
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")


@app.get("/")
async def root():
    """Root endpoint - returns API info or redirects to frontend."""
    return {
        "name": "EulerFlow API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/api/health",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "web_app.main:app",
        host=config.host,
        port=config.port,
        reload=config.debug,
    )
