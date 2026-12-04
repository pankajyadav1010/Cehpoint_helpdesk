from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import get_settings
from app.database import init_db
from app.dependencies.auth import AuthRedirectException
from app.routers.admin import router as admin_router
from app.routers.admin_staff import router as admin_staff_router
from app.routers.agent import router as agent_router
from app.routers.auth import router as auth_router
from app.routers.public import router as public_router
from app.web import render_error


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


def _prefers_json(request: Request) -> bool:
    accept = request.headers.get("accept", "")
    content_type = request.headers.get("content-type", "")
    return (
        ("application/json" in accept and "text/html" not in accept)
        or "application/json" in content_type
    )


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_title, lifespan=lifespan)

    static_dir = Path(__file__).resolve().parent / "static"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    app.include_router(public_router)
    app.include_router(auth_router)
    app.include_router(agent_router)
    app.include_router(admin_router)
    app.include_router(admin_staff_router)

    @app.exception_handler(AuthRedirectException)
    async def auth_redirect_handler(
        _request: Request, exc: AuthRedirectException
    ):
        return RedirectResponse(url=exc.login_url, status_code=303)

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        if _prefers_json(request):
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": exc.detail},
            )
        if exc.status_code == 404:
            title = "Page Not Found"
            message = "The page you requested could not be found."
        elif exc.status_code == 403:
            title = "Access Forbidden"
            message = str(
                exc.detail or "You do not have permission to access this resource."
            )
        else:
            title = "Request Error"
            message = str(exc.detail or "Your request could not be processed.")
        return render_error(request, exc.status_code, title, message)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, _exc: RequestValidationError
    ):
        if _prefers_json(request):
            return JSONResponse(
                status_code=422,
                content={"detail": "Validation failed for request parameters."},
            )
        return render_error(
            request,
            400,
            "Invalid Request",
            "Some request parameters are invalid. Please check the URL or form values.",
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, _exc: Exception):
        if _prefers_json(request):
            return JSONResponse(
                status_code=500,
                content={"detail": "An unexpected internal error occurred."},
            )
        return render_error(
            request,
            500,
            "Something Went Wrong",
            "An unexpected error occurred. Please try again later.",
        )

    return app


app = create_app()
