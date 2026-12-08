"""
LumiSense Raspberry Pi 5 IoT Edge Client
----------------------------------------
Wiring (Raspberry Pi 5 GPIO):
  - BH1750 Light Sensor (I2C): VCC->3.3V (Pin 1), GND->GND (Pin 6), SDA->GPIO2 (Pin 3), SCL->GPIO3 (Pin 5)
  - HC-SR501 PIR Motion:       VCC->5V (Pin 2),   GND->GND (Pin 9), OUT->GPIO4 (Pin 7)
  - RGB LED (Common Cathode):  R->GPIO17 (Pin 11), G->GPIO27 (Pin 13), B->GPIO22 (Pin 15), GND->Pin 14

Run on Raspberry Pi:  python3 pi_client.py
Run simulated mode:   python pi_client.py --simulate
"""

import argparse
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from pubnub.callbacks import SubscribeCallback
from pubnub.pnconfiguration import PNConfiguration
from pubnub.pubnub import PubNub

load_dotenv(Path(__file__).resolve().parent / ".env.pi")

DEVICE_ID = os.getenv("DEVICE_ID", "lumisense-pi-01").strip()
PUBLISH_KEY = os.getenv("PUBNUB_PUBLISH_KEY", "").strip()
SUBSCRIBE_KEY = os.getenv("PUBNUB_SUBSCRIBE_KEY", "").strip()
PI_TOKEN = os.getenv("PUBNUB_PI_TOKEN", "").strip()
SENSOR_CHANNEL = os.getenv("PUBNUB_SENSOR_CHANNEL", "lumisense-sensors").strip()
CONTROL_CHANNEL = os.getenv("PUBNUB_CONTROL_CHANNEL", "lumisense-controls").strip()

COLOUR_MAP = {
    "purple": (0.7, 0.2, 1.0),
    "blue": (0.0, 0.4, 1.0),
    "red": (1.0, 0.1, 0.1),
    "green": (0.1, 1.0, 0.3),
    "white": (1.0, 1.0, 1.0),
}


class HardwareController:
    """Interfaces with Raspberry Pi 5 GPIO/I2C, falling back cleanly in --simulate mode."""

    def __init__(self, simulate: bool = False):
        self.simulate = simulate
        self.sim_step = 0
        self.red_led = self.green_led = self.blue_led = None
        self.pir = None
        self.i2c_bus = None

        if not self.simulate:
            try:
                from gpiozero import MotionSensor, PWMLED
                self.red_led = PWMLED(17)
                self.green_led = PWMLED(27)
                self.blue_led = PWMLED(22)
                self.pir = MotionSensor(4)
                print("[Hardware] GPIO RGB LED (17,27,22) and PIR (4) initialised.")
            except Exception as exc:
                print(f"[Hardware] GPIO unavailable ({exc}); using simulated GPIO.")
                self.simulate = True

            try:
                import smbus2
                self.i2c_bus = smbus2.SMBus(1)
                print("[Hardware] BH1750 I2C bus 1 initialised.")
            except Exception:
                self.i2c_bus = None

    def read_sensors(self) -> tuple:
        if not self.simulate:
            motion = bool(self.pir.motion_detected) if self.pir else True
            lux = self._read_bh1750()
            if lux is not None:
                return round(lux, 1), motion

        # Realistic room cycle for local testing or missing sensor fallback
        scenarios = [
            (95.0, True),    # Dark room with motion -> Auto turns ON at 90%
            (140.0, True),   # Still dark with motion
            (310.0, True),   # Dim room with motion -> Auto dims to 55%
            (540.0, True),   # Bright room -> Auto turns OFF
            (220.0, False),  # No motion -> Auto turns OFF (power saving)
        ]
        lux, motion = scenarios[self.sim_step % len(scenarios)]
        self.sim_step += 1
        return lux, motion

    def _read_bh1750(self):
        if not self.i2c_bus:
            return None
        try:
            data = self.i2c_bus.read_i2c_block_data(0x23, 0x20, 2)
            return (data[1] + (256 * data[0])) / 1.2
        except Exception:
            return None

    def apply_lighting(self, state: dict):
        power = bool(state.get("power", False))
        brightness = max(0, min(100, int(state.get("brightness", 75)))) / 100.0
        colour = state.get("colour", "purple")
        r_base, g_base, b_base = COLOUR_MAP.get(colour, COLOUR_MAP["purple"])

        if not power:
            r = g = b = 0.0
        else:
            r, g, b = r_base * brightness, g_base * brightness, b_base * brightness

        if self.red_led and self.green_led and self.blue_led:
            self.red_led.value = r
            self.green_led.value = g
            self.blue_led.value = b

        status_str = "ON" if power else "OFF"
        print(
            f"[LED UPDATED] Power: {status_str} | Colour: {colour} | "
            f"Brightness: {int(brightness * 100)}% | Auto: {state.get('auto_mode')}"
        )


class ControlSubscribeListener(SubscribeCallback):
    def __init__(self, control_channel: str, hw: HardwareController):
        super().__init__()
        self.control_channel = control_channel
        self.hw = hw

    def status(self, pubnub, status):
        if status.is_error():
            print(f"[PubNub Pi] Status error: {status.category}")

    def message(self, pubnub, message):
        if message.channel == self.control_channel and isinstance(message.message, dict):
            self.hw.apply_lighting(message.message)


def main():
    parser = argparse.ArgumentParser(description="LumiSense Pi 5 PubNub Client")
    parser.add_argument("--simulate", action="store_true", help="Simulate sensor readings")
    args = parser.parse_args()

    if not (PUBLISH_KEY and SUBSCRIBE_KEY and PI_TOKEN):
        raise RuntimeError(
            "Missing Hardware/.env.pi credentials. Run 'python Backend/grant_pi_token.py' first."
        )

    hw = HardwareController(simulate=args.simulate)

    pnconfig = PNConfiguration()
    pnconfig.publish_key = PUBLISH_KEY
    pnconfig.subscribe_key = SUBSCRIBE_KEY
    pnconfig.user_id = DEVICE_ID
    pnconfig.ssl = True  # TLS encryption in transit

    pubnub = PubNub(pnconfig)
    pubnub.set_token(PI_TOKEN)  # Least-privilege PAM v3 token (no Secret Key on device!)

    listener = ControlSubscribeListener(CONTROL_CHANNEL, hw)
    pubnub.add_listener(listener)
    pubnub.subscribe().channels(CONTROL_CHANNEL).execute()

    print(f"[LumiSense Pi] Connected as '{DEVICE_ID}' over TLS with PAM token.")
    print(f"[LumiSense Pi] Publishing sensors -> '{SENSOR_CHANNEL}' | Listening -> '{CONTROL_CHANNEL}'")

    try:
        while True:
            lux, motion = hw.read_sensors()
            payload = {
                "device_id": DEVICE_ID,
                "light_level": lux,
                "motion_detected": motion,
            }
            envelope = pubnub.publish().channel(SENSOR_CHANNEL).message(payload).sync()
            if envelope.status.is_error():
                print(f"[LumiSense Pi] Publish rejected (check PAM permissions): {envelope.status.category}")
            else:
                print(f"[SENSOR SENT] Light: {lux} lux | Motion: {motion}")
            time.sleep(5)
    except KeyboardInterrupt:
        print("\n[LumiSense Pi] Shutting down cleanly...")
    finally:
        pubnub.unsubscribe_all()
        pubnub.stop()


if __name__ == "__main__":
    main()