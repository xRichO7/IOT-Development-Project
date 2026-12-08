# Generative AI Declaration & Log

**Project:** LumiSense — Smart Adaptive Room Lighting IoT System
**Module:** Software Development IoT (DkIT)
**AI Policy:** Open Use (Acknowledged in accordance with DkIT Academic Integrity Policy)

## Summary of AI Assistance (using AntiGravity)

| Area | Issue / Prompt Goal | Assistance Provided & Student Verification |
| :--- | :--- | :--- |
| **Environment & Path Debugging** | PowerShell failed to recognise `pip` and `uvicorn` commands on Windows Python 3.14. | Located the local Python 3.14 interpreter path and verified package installations (`pubnub`, `pwdlib[argon2]`, `pyjwt`). |
| **Database & Startup Error Handling** | `lighting.db` remained at `0` bytes and lacked error guards on startup. | Verified `create_database()` execution inside FastAPI `lifespan`, added defensive column checks, and verified parameterized SQLite queries. |
| **PubNub SDK & Token Troubleshooting** | Verified `pubnub` v10.9.1 callback methods, `UUID` config validation, and PAM v3 `grant_token` error handling. | Tested TLS publish/subscribe callbacks and exception handling for malformed payloads and rejected PAM tokens. |
| **FastAPI Route & Auth Debugging** | Checked `OAuth2PasswordRequestForm`, `CurrentUser` `401` error handling, and `Jinja2Templates` static file paths (`__init__.py` package naming). | Verified unauthenticated endpoints return `401 Unauthorized` and tested end-to-end login and dashboard updates. |
| **Gemini Chat Link (CSS Styling)** | **Gemini CSS Chat Link:**https://share.gemini.google/ZcjuEH8O68bDir  |
