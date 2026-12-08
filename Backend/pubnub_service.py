import os
from pubnub.callbacks import SubscribeCallback
from pubnub.models.consumer.v3.channel import Channel
from pubnub.pnconfiguration import PNConfiguration
from pubnub.pubnub import PubNub


class SensorSubscribeListener(SubscribeCallback):
    def __init__(self, sensor_channel: str, on_sensor_data):
        super().__init__()
        self.sensor_channel = sensor_channel
        self.on_sensor_data = on_sensor_data

    def status(self, pubnub, status):
        if status.is_error():
            print(f"[PubNub] Connection status error: {status.category}")

    def message(self, pubnub, message):
        if message.channel != self.sensor_channel:
            return
        payload = message.message
        if not isinstance(payload, dict):
            return
        try:
            light_level = float(payload["light_level"])
            motion_detected = bool(payload["motion_detected"])
            self.on_sensor_data(light_level, motion_detected)
        except (KeyError, TypeError, ValueError) as exc:
            print(f"[PubNub] Ignored malformed sensor payload: {exc}")


class PubNubBridge:
    """Manages TLS-encrypted PubNub communication and Access Manager v3 tokens."""

    def __init__(self, on_sensor_data=None):
        self.publish_key = os.getenv("PUBNUB_PUBLISH_KEY", "").strip()
        self.subscribe_key = os.getenv("PUBNUB_SUBSCRIBE_KEY", "").strip()
        self.secret_key = os.getenv("PUBNUB_SECRET_KEY", "").strip()
        self.sensor_channel = os.getenv("PUBNUB_SENSOR_CHANNEL", "lumisense-sensors").strip()
        self.control_channel = os.getenv("PUBNUB_CONTROL_CHANNEL", "lumisense-controls").strip()
        self.on_sensor_data = on_sensor_data
        self.pubnub = None
        self.listener = None

    @property
    def is_configured(self) -> bool:
        return bool(self.publish_key and self.subscribe_key and self.secret_key)

    def _build_client(self) -> PubNub:
        pnconfig = PNConfiguration()
        pnconfig.publish_key = self.publish_key
        pnconfig.subscribe_key = self.subscribe_key
        pnconfig.secret_key = self.secret_key
        pnconfig.user_id = "lumisense-web-server"
        pnconfig.ssl = True  # Enforce TLS encryption in transit
        return PubNub(pnconfig)

    def start(self):
        if not self.is_configured:
            print("[PubNub] Keys missing in .env — PubNub listener disabled.")
            return
        self.pubnub = self._build_client()
        if self.on_sensor_data:
            self.listener = SensorSubscribeListener(self.sensor_channel, self.on_sensor_data)
            self.pubnub.add_listener(self.listener)
            self.pubnub.subscribe().channels(self.sensor_channel).execute()
            print(f"[PubNub] Subscribed over TLS to '{self.sensor_channel}'")

    def stop(self):
        if self.pubnub:
            self.pubnub.unsubscribe_all()
            self.pubnub.stop()
            self.pubnub = None

    def publish_control(self, lighting_state: dict):
        """Publish updated lighting commands to the IoT device over TLS."""
        if not self.pubnub:
            return
        self.pubnub.publish().channel(self.control_channel).message(lighting_state).pn_async(
            lambda result, status: None
        )

    def grant_device_token(self, device_id: str = "lumisense-pi-01", ttl_minutes: int = 1440) -> str:
        """Issue a least-privilege PAM v3 token: write-only sensors, read-only controls."""
        if not self.is_configured:
            raise RuntimeError("PubNub keys are not configured in .env")
        client = self.pubnub or self._build_client()
        envelope = (
            client.grant_token()
            .channels([
                Channel.id(self.sensor_channel).write(),
                Channel.id(self.control_channel).read(),
            ])
            .authorized_user(device_id)
            .ttl(ttl_minutes)
            .sync()
        )
        return envelope.result.get_token()