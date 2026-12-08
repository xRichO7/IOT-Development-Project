from pathlib import Path
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_secret_key: SecretStr
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    admin_username: str
    admin_password: SecretStr
    cookie_secure: bool = False
    enable_docs: bool = False

    pubnub_publish_key: str = ""
    pubnub_subscribe_key: str = ""
    pubnub_secret_key: SecretStr = SecretStr("")
    pubnub_sensor_channel: str = "lumisense-sensors"
    pubnub_control_channel: str = "lumisense-controls"


settings = Settings()