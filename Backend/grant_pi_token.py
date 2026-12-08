import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
load_dotenv(PROJECT_ROOT / ".env")

from pubnub_service import PubNubBridge

DEVICE_ID = "lumisense-pi-01"


def main():
    bridge = PubNubBridge()
    token = bridge.grant_device_token(device_id=DEVICE_ID, ttl_minutes=1440)

    pi_env_path = PROJECT_ROOT / "Hardware" / ".env.pi"
    pi_env_content = (
        f"DEVICE_ID={DEVICE_ID}\n"
        f"PUBNUB_PUBLISH_KEY={os.getenv('PUBNUB_PUBLISH_KEY', '').strip()}\n"
        f"PUBNUB_SUBSCRIBE_KEY={os.getenv('PUBNUB_SUBSCRIBE_KEY', '').strip()}\n"
        f"PUBNUB_PI_TOKEN={token}\n"
        f"PUBNUB_SENSOR_CHANNEL={os.getenv('PUBNUB_SENSOR_CHANNEL', 'lumisense-sensors').strip()}\n"
        f"PUBNUB_CONTROL_CHANNEL={os.getenv('PUBNUB_CONTROL_CHANNEL', 'lumisense-controls').strip()}\n"
    )
    pi_env_path.write_text(pi_env_content, encoding="utf-8")
    print(f"[OK] Wrote least-privilege PAM v3 token to {pi_env_path} (valid 24h, no Secret Key included).")


if __name__ == "__main__":
    main()