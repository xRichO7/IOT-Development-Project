import hashlib
import hmac
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
FRONTEND_DIR = PROJECT_ROOT / "Frontend"
sys.path.insert(0, str(BACKEND_DIR))

load_dotenv(PROJECT_ROOT / ".env")

from database import (
    authenticate_user,
    create_database,
    get_latest_reading,
    get_lighting_state,
    get_readings,
    save_reading,
    update_lighting_state,
)
from pubnub_service import PubNubBridge

APP_SECRET_KEY = os.getenv("APP_SECRET_KEY")
if not APP_SECRET_KEY:
    raise RuntimeError("APP_SECRET_KEY must be set in .env")

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
ENABLE_DOCS = os.getenv("ENABLE_DOCS", "false").lower() == "true"
SESSION_COOKIE_NAME = "lumisense_session"
SESSION_TTL_SECONDS = 8 * 3600


# --- Real-Time Sensor Stream Processor (MLO3) ---
def process_sensor_stream(light_level: float, motion_detected: bool) -> dict:
    """Analyse incoming sensor stream and auto-adjust lights when Auto Mode is enabled."""
    before_state = get_lighting_state()

    if not motion_detected:
        room_status = "Idle - No Motion"
        if before_state["auto_mode"]:
            update_lighting_state(power=False)
    elif light_level < 200:
        room_status = "Active - Dark Room"
        if before_state["auto_mode"]:
            update_lighting_state(power=True, brightness=90)
    elif light_level < 450:
        room_status = "Active - Dim Room"
        if before_state["auto_mode"]:
            update_lighting_state(power=True, brightness=55)
    else:
        room_status = "Active - Bright Room"
        if before_state["auto_mode"]:
            update_lighting_state(power=False)

    save_reading(light_level, motion_detected, room_status)
    after_state = get_lighting_state()

    if after_state != before_state:
        pubnub_bridge.publish_control(after_state)

    return {
        "light_level": light_level,
        "motion_detected": motion_detected,
        "room_status": room_status,
        "lighting": after_state,
    }


pubnub_bridge = PubNubBridge(on_sensor_data=process_sensor_stream)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_database(ADMIN_USERNAME, ADMIN_PASSWORD)
    pubnub_bridge.start()
    yield
    pubnub_bridge.stop()


app = FastAPI(
    title="LumiSense IoT Server",
    docs_url="/docs" if ENABLE_DOCS else None,
    redoc_url=None,
    openapi_url="/openapi.json" if ENABLE_DOCS else None,
    lifespan=lifespan,
)

app.mount("/css", StaticFiles(directory=FRONTEND_DIR / "css"), name="css")


# --- Session Authentication Helpers ---
def create_session_token(username: str) -> str:
    expires = int(time.time()) + SESSION_TTL_SECONDS
    payload = f"{username}:{expires}"
    sig = hmac.new(
        APP_SECRET_KEY.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{payload}:{sig}"


def verify_session_token(token: str) -> str:
    if not token or token.count(":") != 2:
        return None
    username, expires_str, provided_sig = token.split(":")
    try:
        expires = int(expires_str)
    except ValueError:
        return None
    if time.time() > expires:
        return None

    payload = f"{username}:{expires_str}"
    expected_sig = hmac.new(
        APP_SECRET_KEY.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(provided_sig, expected_sig):
        return None
    return username


def require_auth(request: Request) -> str:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    auth_header = request.headers.get("Authorization", "")
    if not token and auth_header.startswith("Bearer "):
        token = auth_header.removeprefix("Bearer ").strip()

    username = verify_session_token(token)
    if not username:
        raise HTTPException(status_code=401, detail="Authentication required")
    return username


# --- Models ---
class LoginRequest(BaseModel):
    username: str
    password: str


class SensorPayload(BaseModel):
    light_level: float
    motion_detected: bool


class DeviceTokenRequest(BaseModel):
    device_id: str = "lumisense-pi-01"
    ttl_minutes: int = 1440


# --- Frontend Page Routes ---
@app.get("/login")
def login_page():
    return FileResponse(FRONTEND_DIR / "login.html")


@app.get("/script.js")
def serve_script():
    return FileResponse(FRONTEND_DIR / "script.js")


@app.get("/")
def dashboard_page(request: Request):
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not verify_session_token(token):
        return RedirectResponse(url="/login", status_code=302)
    return FileResponse(FRONTEND_DIR / "index.html")


# --- Auth Endpoints ---
@app.post("/auth/login")
def login(creds: LoginRequest, response: Response):
    if not authenticate_user(creds.username, creds.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    token = create_session_token(creds.username)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        max_age=SESSION_TTL_SECONDS,
    )
    return {"message": "Login successful", "username": creds.username}


@app.post("/auth/logout")
def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE_NAME)
    return {"message": "Logged out"}


# --- Protected Sensor, Lighting & Device Security Endpoints ---
@app.get("/sensors")
def get_sensors(user: str = Depends(require_auth)):
    return get_latest_reading()


@app.get("/sensors/history")
def sensor_history(user: str = Depends(require_auth)):
    return get_readings(limit=10)


@app.post("/sensors/save")
def save_sensor_reading(payload: SensorPayload, user: str = Depends(require_auth)):
    return process_sensor_stream(payload.light_level, payload.motion_detected)


@app.get("/lights")
def get_lights(user: str = Depends(require_auth)):
    return get_lighting_state()


@app.put("/lights/power/{status}")
def change_power(status: bool, user: str = Depends(require_auth)):
    state = update_lighting_state(power=status, auto_mode=False)
    pubnub_bridge.publish_control(state)
    return state


@app.put("/lights/auto/{enabled}")
def change_auto_mode(enabled: bool, user: str = Depends(require_auth)):
    state = update_lighting_state(auto_mode=enabled)
    pubnub_bridge.publish_control(state)
    return state


@app.put("/lights/brightness/{level}")
def change_brightness(level: int, user: str = Depends(require_auth)):
    if level < 0 or level > 100:
        raise HTTPException(status_code=400, detail="Brightness must be between 0 and 100")
    state = update_lighting_state(brightness=level, auto_mode=False)
    pubnub_bridge.publish_control(state)
    return state


@app.put("/lights/colour/{colour}")
def change_colour(colour: str, user: str = Depends(require_auth)):
    allowed = {"purple", "blue", "red", "green", "white"}
    if colour not in allowed:
        raise HTTPException(status_code=400, detail="Unsupported colour")
    state = update_lighting_state(colour=colour)
    pubnub_bridge.publish_control(state)
    return state


@app.post("/devices/token")
def issue_device_token(req: DeviceTokenRequest, user: str = Depends(require_auth)):
    token = pubnub_bridge.grant_device_token(req.device_id, req.ttl_minutes)
    return {"device_id": req.device_id, "ttl_minutes": req.ttl_minutes, "token": token}