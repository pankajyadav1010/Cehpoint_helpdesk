from pathlib import Path
from fastapi import Request
from fastapi.templating import Jinja2Templates

from app.config import get_settings

_TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(_TEMPLATES_DIR))


def format_utc(dt) -> str:
    """Format a datetime consistently in UTC for agent views."""
    if dt is None:
        return ""
    return dt.strftime("%Y-%m-%d %H:%M UTC")


templates.env.filters["format_utc"] = format_utc
templates.env.globals["app_title"] = get_settings().app_title


def render_error(
    request: Request,
    status_code: int,
    title: str,
    message: str,
):
    """Render a user-friendly error page without leaking internals."""
    return templates.TemplateResponse(
        request=request,
        name="error.html",
        context={
            "status_code": status_code,
            "error_title": title,
            "error_message": message,
        },
        status_code=status_code,
    )
