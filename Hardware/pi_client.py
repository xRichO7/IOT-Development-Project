"""
LumiSense Raspberry Pi 5 IoT Edge Client
----------------------------------------
Wiring (Raspberry Pi 5 GPIO):
  - GY-302 BH1750 Light Sensor (I2C 0x23): VCC->Pin 1 (3.3V), GND->Pin 6, SDA->Pin 3 (GPIO2), SCL->Pin 5 (GPIO3)
  - WINGONEER DS3231 RTC       (I2C 0x68): VCC->Pin 1 (3.3V), GND->Pin 6, SDA->Pin 3 (GPIO2), SCL->Pin 5 (GPIO3)
  - WS2812 8-LED RGB Module    (SPI0):     5V->Pin 2 (5V),    GND->Pin 9, DIN->Pin 19 (GPIO10 / MOSI)

Run on Raspberry Pi 5:  python3 pi_client.py
Run simulated mode:     python pi_client.py --simulate
"""

import argparse
from datetime import UTC, datetime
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

COLOUR_RGB_255 = {
    "purple": (180, 50, 255),
    "blue": (0, 102, 255),
    "red": (255, 25, 25),
    "green": (25, 255, 75),
    "white": (255, 255, 255),
}


def _bcd_to_int(bcd: int) -> int:
    return ((bcd >> 4) * 10) + (bcd & 0x0F)


class HardwareController:
    BH1750_ADDR = 0x23
    DS3231_ADDR = 0x68

    def __init__(self, simulate: bool = False):
        self.simulate = simulate
        self.sim_step = 0
        self.i2c_bus = None
        self.neo_strip = None

        if not self.simulate:
            try:
                import smbus2
                self.i2c_bus = smbus2.SMBus(1)
                print("[Hardware] I2C Bus 1 initialised for BH1750 (0x23) & DS3231 (0x68).")
            except Exception as exc:
                print(f"[Hardware] I2C unavailable ({exc}); falling back to simulated sensors.")
                self.simulate = True

            try:
                from pi5neo import Pi5Neo
                self.neo_strip = Pi5Neo("/dev/spidev0.0", 8, 800)
                print("[Hardware] WS2812 8-LED module initialised on SPI0 (GPIO 10 / Pin 19).")
            except Exception as exc:
                print(f"[Hardware] WS2812 SPI driver unavailable ({exc}); logging LED state to console.")
                self.neo_strip = None

    def read_rtc_time(self) -> tuple[str, int]:
        if self.i2c_bus:
            try:
                regs = self.i2c_bus.read_i2c_block_data(self.DS3231_ADDR, 0x00, 3)
                sec = _bcd_to_int(regs[0] & 0x7F)
                minute = _bcd_to_int(regs[1] & 0x7F)
                hour = _bcd_to_int(regs[2] & 0x3F)
                return f"{hour:02d}:{minute:02d}:{sec:02d}", hour
            except Exception:
                pass
        now = datetime.now(UTC)
        return now.strftime("%H:%M:%S"), now.hour

    def read_bh1750_lux(self) -> float | None:
        if not self.i2c_bus:
            return None
        try:
            data = self.i2c_bus.read_i2c_block_data(self.BH1750_ADDR, 0x20, 2)
            return round((data[1] + (256 * data[0])) / 1.2, 1)
        except Exception:
            return None

    def read_sensors(self) -> tuple[float, bool, str]:
        rtc_time_str, hour = self.read_rtc_time()
        if not self.simulate:
            lux = self.read_bh1750_lux()
            if lux is not None:
                active_window = 7 <= hour <= 23
                return lux, active_window, rtc_time_str

        scenarios = [
            (95.0, True),
            (140.0, True),
            (310.0, True),
            (540.0, True),
            (220.0, False),
        ]
        lux, active = scenarios[self.sim_step % len(scenarios)]
        self.sim_step += 1
        return lux, active, rtc_time_str

    def apply_lighting(self, state: dict):
        power = bool(state.get("power", False))
        brightness_pct = max(0, min(100, int(state.get("brightness", 75))))
        scale = brightness_pct / 100.0
        colour = state.get("colour", "purple")
        base_r, base_g, base_b = COLOUR_RGB_255.get(colour, COLOUR_RGB_255["purple"])

        if not power:
            r = g = b = 0
        else:
            r, g, b = int(base_r * scale), int(base_g * scale), int(base_b * scale)

        if self.neo_strip:
            try:
                self.neo_strip.fill_strip(r, g, b)
                self.neo_strip.update_strip()
            except Exception as exc:
                print(f"[Hardware] WS2812 update warning: {exc}")

        status_str = "ON" if power else "OFF"
        print(
            f"[WS2812 UPDATED] Power: {status_str} | Colour: {colour} RGB({r},{g},{b}) | "
            f"Brightness: {brightness_pct}% | Auto: {state.get('auto_mode')}"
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
    pnconfig.ssl = True

    pubnub = PubNub(pnconfig)
    pubnub.set_token(PI_TOKEN)

    listener = ControlSubscribeListener(CONTROL_CHANNEL, hw)
    pubnub.add_listener(listener)
    pubnub.subscribe().channels(CONTROL_CHANNEL).execute()

    print(f"[LumiSense Pi] Connected as '{DEVICE_ID}' over TLS with PAM v3 token.")

    try:
        while True:
            lux, motion_active, rtc_time = hw.read_sensors()
            payload = {
                "device_id": DEVICE_ID,
                "light_level": lux,
                "motion_detected": motion_active,
                "rtc_time": rtc_time,
            }
            envelope = pubnub.publish().channel(SENSOR_CHANNEL).message(payload).sync()
            if envelope.status.is_error():
                print(f"[LumiSense Pi] Publish rejected: {envelope.status.category}")
            else:
                print(f"[SENSOR SENT @ {rtc_time}] Light: {lux} lux | Active: {motion_active}")
            time.sleep(5)
    except KeyboardInterrupt:
        print("\n[LumiSense Pi] Shutting down cleanly...")
    finally:
        pubnub.unsubscribe_all()
        pubnub.stop()


if __name__ == "__main__":
    main()