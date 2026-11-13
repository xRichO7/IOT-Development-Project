from fastapi import FastAPI

app = FastAPI()

sensor_data = {
    "light_level": 350,
    "motion_detected": True
}

lighting_data = {
    "power": True,
    "brightness": 75,
    "colour": "purple"
}

@app.get("/")
def home():
    return {"message": "Smart Lighting System API"}

@app.get("/sensors")
def get_sensors():
    return sensor_data

@app.get("/lights")
def get_lights():
    return lighting_data

@app.put("/lights/power/{status}")
def change_power(status: bool):
    lighting_data["power"] = status
    return lighting_data


@app.put("/lights/brightness/{level}")
def change_brightness(level: int):
    if level < 0 or level > 100:
        return {"error": "Brightness must be between 0 and 100"}

    lighting_data["brightness"] = level
    return lighting_data


@app.put("/lights/colour/{colour}")
def change_colour(colour: str):
    lighting_data["colour"] = colour
    return lighting_data
