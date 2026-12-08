## IOT-Development-Project

**GitHub Repository:** https://github.com/xRichO7/IOT-Development-Project

LumiSense is a remote monitoring and adaptive RGB room lighting prototype built with a Raspberry Pi 5, PubNub, FastAPI and SQLite. The systems monitors ambient room light intensity and real clock activity from the hardware, processing incoming telemetry streams in real time to classify room conditions. It automatically adjusts RGB lighting brightness when Adaptive Auto-Mode is active and allows authenticated users to monitor and control their lights remotely through a secure web dashboard

## System Architechture and Data Flow 
![alt text](image.png)


## Hardware Components and Raspberry Pi 5 Wiring
| Components   |
| -------- | 
| GY-302 BH1750 Light Sensor  | 
| WINGONEER DS3231 RTC | 
| WS2812 8-LED RGB Module    | 


## Security Architecture

### 1. Data in Transit
* **PubNub TLS Encryption:** Both `Backend/pubnub_service.py` and `Hardware/pi_client.py` enforce `pnconfig.ssl = True`, encrypting all publish/subscribe payloads in transit over TLS.
* **Web Traffic & Token Transport:** Structured behind an Nginx HTTPS reverse proxy forwarding to Uvicorn bound locally on `127.0.0.1:8000`. Authentication uses signed HS256 JWTs (`PyJWT`) via `Bearer` headers and `HttpOnly`, `SameSite=Lax` cookies.

### 2. Data at Rest
* **Password Hashing:** User credentials in SQLite (`users` table) are hashed at rest using Argon2id (`pwdlib.PasswordHash.recommended()`), incorporating a cryptographic per-user salt.
* **Secret Management:** All sensitive keys (`APP_SECRET_KEY`, `PUBNUB_SECRET_KEY`, admin credentials) reside strictly in untracked `.env` / `.env.pi` files blocked by `.gitignore` and wrapped in Pydantic `SecretStr` (`Backend/config.py`).
* **SQL Injection Prevention:** All database operations in `Backend/database.py` use parameterized `?` placeholders.

### 3. Pub-Sub Channel & Endpoint Access Control
* **Least-Privilege PAM v3 Tokens:** `PUBNUB_SECRET_KEY` never leaves the backend server. `Backend/grant_pi_token.py` (and `POST /api/devices/token`) issues a time-limited (24-hour TTL) PubNub Access Manager v3 token bound to `lumisense-pi-01`, granting write-only access to `lumisense-sensors` and read-only access to `lumisense-controls`.
* **Locked API & Hardened Server Config:** Every `/api/*` sensor, lighting, and device-token endpoint requires a valid `CurrentUser` JWT dependency (`401 Unauthorized` when unauthenticated), and FastAPI's default `/docs` and `/openapi.json` routes are disabled by default.

---

## Running the Project

pip install -r requirements.txt
python Backend/grant_pi_token.py
python -m uvicorn Backend.main:app --host 127.0.0.1 --port 8000
python Hardware/pi_client.py --simulate

## Hardware Wiring Diagram
![alt text](image-1.png)

## Known Issues 
Pi SD card was flashed for campus Wi-Fi, so --simulate generates sensor values over live PubNub Cloud TLS and PAM

PIR motion sensor pins were damaged, room activity uses the DS3231 RTC schedule 

AWS EC2 and custom https domain was unfortunately completed. Instead uvicorn is configured to bind locally