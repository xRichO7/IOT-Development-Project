const API_URL = "http://127.0.0.1:8000";

async function loadSensors() {
    try {
        const response = await fetch(`${API_URL}/sensors`)
        const data = await response.json();

        document.getElementById("lightLevel").textContent =
            data.light_level + " lux";

        document.getElementById("motionStatus").textContent =
            data.motion_detected ? "Detected" : "No Movement";

    } catch (error) {
        console.log("Could not load sensor information", error);
    }
}

async function loadLights() {
    try {
        const response = await fetch(`${API_URL}/lights`);
        const data = await response.json();

        document.getElementById("powerButton").textContent =
            data.power ? "Turn Off" : "Turn On"

        document.getElementById("brightness").value = data.brightness;
        document.getElementById("brightnessValue").textContent =
            data.brightness + "%"

        document.getElementById("colour").value = data.colour;

    } catch (error) {
        console.log("Could not load lighting settings", error);
    }
}

async function togglePower() {
    const button = document.getElementById("powerButton");

    const currentPower = button.textContent === "Turn Off";
    const newPower = !currentPower;

    await fetch(`${API_URL}/lights/power/${newPower}`, {
        method: "PUT"
    })

    loadLights()
}

function updateBrightnessValue() {
    const brightness = document.getElementById("brightness").value

    document.getElementById("brightnessValue").textContent =
        brightness + "%"
}

async function changeBrightness() {
    const brightness = document.getElementById("brightness").value

    await fetch(`${API_URL}/lights/brightness/${brightness}`, {
        method: "PUT"
    })

    loadLights()
}

async function changeColour() {
    const colour = document.getElementById("colour").value

    await fetch(`${API_URL}/lights/colour/${colour}`, {
        method: "PUT"
    })

    loadLights()
}

loadSensors()
loadLights()