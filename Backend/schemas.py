from pydantic import BaseModel, Field


class Token(BaseModel):
    access_token: str
    token_type: str


class UserPublic(BaseModel):
    id: int
    username: str


class SensorCreate(BaseModel):
    light_level: float = Field(ge=0)
    motion_detected: bool


class SensorResponse(BaseModel):
    id: int | None = None
    light_level: float
    motion_detected: bool
    room_status: str
    timestamp: str | None = None


class LightingStateResponse(BaseModel):
    power: bool
    brightness: int = Field(ge=0, le=100)
    colour: str = Field(min_length=3, max_length=20)
    auto_mode: bool


class DeviceTokenRequest(BaseModel):
    device_id: str = Field(default="lumisense-pi-01", min_length=3, max_length=50)
    ttl_minutes: int = Field(default=1440, ge=5, le=10080)