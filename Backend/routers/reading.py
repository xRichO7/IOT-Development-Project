from fastapi import APIRouter, HTTPException, status

from auth import CurrentUser
from database import (
    get_latest_reading,
    get_lighting_state,
    get_readings,
    update_lighting_state,
)
from pubnub_service import process_sensor_stream, pubnub_bridge
from schemas import (
    DeviceTokenRequest,
    LightingStateResponse,
    SensorCreate,
    SensorResponse,
)

router = APIRouter()


@router.get("/sensors", response_model=SensorResponse)
async def get_sensors(current_user: CurrentUser):
    return get_latest_reading()


@router.get("/sensors/history", response_model=list[SensorResponse])
async def sensor_history(current_user: CurrentUser):
    return get_readings(limit=10)


@router.post("/sensors/save")
async def save_sensor_reading(reading: SensorCreate, current_user: CurrentUser):
    return process_sensor_stream(reading.light_level, reading.motion_detected)


@router.get("/lights", response_model=LightingStateResponse)
async def get_lights(current_user: CurrentUser):
    return get_lighting_state()


@router.put("/lights/power/{power_status}", response_model=LightingStateResponse)
async def change_power(power_status: bool, current_user: CurrentUser):
    state = update_lighting_state(power=power_status, auto_mode=False)
    pubnub_bridge.publish_control(state)
    return state


@router.put("/lights/auto/{enabled}", response_model=LightingStateResponse)
async def change_auto_mode(enabled: bool, current_user: CurrentUser):
    state = update_lighting_state(auto_mode=enabled)
    pubnub_bridge.publish_control(state)
    return state


@router.put("/lights/brightness/{level}", response_model=LightingStateResponse)
async def change_brightness(level: int, current_user: CurrentUser):
    if level < 0 or level > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Brightness must be between 0 and 100",
        )
    state = update_lighting_state(brightness=level, auto_mode=False)
    pubnub_bridge.publish_control(state)
    return state


@router.put("/lights/colour/{colour}", response_model=LightingStateResponse)
async def change_colour(colour: str, current_user: CurrentUser):
    allowed = {"purple", "blue", "red", "green", "white"}
    if colour not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported colour",
        )
    state = update_lighting_state(colour=colour)
    pubnub_bridge.publish_control(state)
    return state


@router.post("/devices/token")
async def issue_device_token(req: DeviceTokenRequest, current_user: CurrentUser):
    token = pubnub_bridge.grant_device_token(req.device_id, req.ttl_minutes)
    return {"device_id": req.device_id, "ttl_minutes": req.ttl_minutes, "token": token}