import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
FRONTEND_DIR = PROJECT_ROOT / "Frontend"
TEMPLATES_DIR = PROJECT_ROOT / "Templates"
sys.path.insert(0, str(BACKEND_DIR))

from auth import SESSION_COOKIE_NAME, hash_password, verify_access_token
from config import settings
from database import create_database
from pubnub_service import pubnub_bridge
from routers import reading, user


@asynccontextmanager
async def lifespan(_app: FastAPI):
    create_database(
        settings.admin_username,
        hash_password(settings.admin_password.get_secret_value()),
    )
    pubnub_bridge.start()
    yield
    pubnub_bridge.stop()


app = FastAPI(
    title="LumiSense IoT Server",
    docs_url="/docs" if settings.enable_docs else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.enable_docs else None,
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

app.include_router(user.router, prefix="/api/user", tags=["user"])
app.include_router(reading.router, prefix="/api", tags=["reading"])


@app.get("/login", include_in_schema=False, name="login_page")
async def login_page(request: Request):
    return templates.TemplateResponse(
        request,
        "login.html",
        {"title": "Login"},
    )


@app.get("/", include_in_schema=False, name="home")
async def home(request: Request):
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token or not verify_access_token(token):
        return RedirectResponse(url="/login", status_code=302)
    return templates.TemplateResponse(
        request,
        "index.html",
        {"title": "Dashboard"},
    )