import time
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_v1_router
from app.core.config import settings
from app.core.exceptions import (
    AppException,
    app_exception_handler,
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.logging import logger, setup_logging
from app.db.redis import check_redis_health, close_redis
from app.db.session import check_db_health, engine
from app.workers.scheduler import BackgroundScheduler

_scheduler = BackgroundScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifecycle management: startup and graceful shutdown."""
    setup_logging()
    logger.info("app_starting", app_name=settings.PROJECT_NAME, env=settings.ENVIRONMENT)
    _scheduler.start()

    yield

    logger.info("app_shutting_down")
    await _scheduler.stop()
    await close_redis()
    await engine.dispose()
    logger.info("app_stopped_cleanly")


def create_application() -> FastAPI:
    """FastAPI application factory."""
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version="0.1.0",
        description="Production-grade AI-Powered Personalized Learning Platform Backend",
        openapi_url=f"{settings.API_V1_STR}/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # Global exception handlers
    app.add_exception_handler(AppException, app_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_exception_handler)  # type: ignore[arg-type]

    # CORS configuration (disable credentials when wildcard origin is active per CORS spec)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials="*" not in settings.CORS_ORIGINS,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[
            "X-Request-ID",
            "X-Process-Time",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "X-RateLimit-Reset",
            "Retry-After",
        ],
    )

    # Request ID, Security Headers, and Latency Middleware
    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        start_time = time.perf_counter()

        response: Response = await call_next(request)

        process_time = time.perf_counter() - start_time
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time"] = f"{process_time:.4f}s"
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")

        rl_headers: dict[str, str] | None = getattr(request.state, "rate_limit_headers", None)
        if rl_headers:
            for k, v in rl_headers.items():
                response.headers.setdefault(k, v)

        return response

    # -------------------------------------------------------------
    # Health Endpoints
    # -------------------------------------------------------------
    @app.get("/health/live", tags=["Health"], summary="Liveness Probe")
    async def liveness_check() -> dict:
        """Kubernetes/Docker liveness check. Always returns 200 when container is running."""
        return {
            "status": "ok",
            "app": settings.PROJECT_NAME,
            "environment": settings.ENVIRONMENT,
        }

    @app.get("/health/ready", tags=["Health"], summary="Readiness Probe")
    async def readiness_check() -> JSONResponse:
        """Kubernetes/Docker readiness check. Validates DB & Redis connectivity."""
        db_healthy = await check_db_health()
        redis_healthy = await check_redis_health()

        is_ready = db_healthy and redis_healthy
        http_status = status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE

        payload = {
            "status": "ready" if is_ready else "degraded",
            "checks": {
                "database": "connected" if db_healthy else "disconnected",
                "redis": "connected" if redis_healthy else "disconnected",
            },
        }
        return JSONResponse(status_code=http_status, content=payload)

    @app.get("/", tags=["Root"])
    async def root() -> dict:
        return {
            "message": f"Welcome to {settings.PROJECT_NAME} API",
            "documentation": "/docs",
            "health": "/health/live",
        }

    # Include API v1 routes
    app.include_router(api_v1_router, prefix=settings.API_V1_STR)

    return app


app = create_application()
