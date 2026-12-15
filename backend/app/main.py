from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import AppException
from app.core.logging import configure_logging, logger
from app.core.middleware import RequestContextMiddleware
from app.core.security import decode_jwt_token
from app.core.ws_hub import ws_hub


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging("INFO")
    logger.info("Starting %s (%s) in %s mode", settings.APP_NAME, settings.APP_VERSION, settings.ENV)
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
        docs_url="/docs" if settings.is_development else None,
        redoc_url="/redoc" if settings.is_development else None,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException):
        request_id = getattr(request.state, "request_id", None)
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "request_id": request_id,
                    "details": exc.details,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        request_id = getattr(request.state, "request_id", None)
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Request validation failed.",
                    "request_id": request_id,
                    "details": {"errors": exc.errors()},
                }
            },
        )

    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @app.websocket("/ws/events")
    async def websocket_events(websocket: WebSocket):
        token = websocket.query_params.get("token")
        if not token:
            await websocket.close(code=4401)
            return
        try:
            payload = decode_jwt_token(token, expected_type="access")
        except ValueError:
            await websocket.close(code=4401)
            return

        org_id = str(payload.get("org_id") or "")
        await ws_hub.connect(org_id, websocket)
        await websocket.send_json(
            {
                "type": "connected",
                "user_id": payload.get("sub"),
                "organization_id": org_id,
            }
        )
        try:
            while True:
                data = await websocket.receive_text()
                if data == "ping":
                    await websocket.send_text("pong")
        except WebSocketDisconnect:
            ws_hub.disconnect(org_id, websocket)

    return app


app = create_app()
