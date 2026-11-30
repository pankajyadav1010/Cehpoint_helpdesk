from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import get_settings
from app.database import init_db
from app.routers.agent import router as agent_router
from app.routers.public import router as public_router
from app.web import render_error


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_title, lifespan=lifespan)

    static_dir = Path(__file__).resolve().parent / "static"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    app.include_router(public_router)
    app.include_router(agent_router)

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        title = "Page Not Found" if exc.status_code == 404 else "Request Error"
        message = (
            "The page you requested could not be found."
            if exc.status_code == 404
            else "Your request could not be processed."
        )
        return render_error(request, exc.status_code, title, message)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, _exc: RequestValidationError
    ):
        return render_error(
            request,
            400,
            "Invalid Request",
            "Some request parameters are invalid. Please check the URL or form values.",
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, _exc: Exception):
        return render_error(
            request,
            500,
            "Something Went Wrong",
            "An unexpected error occurred. Please try again later.",
        )

    return app


app = create_app()
