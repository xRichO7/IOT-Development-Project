let currentPowerState = false;
let currentAutoState = true;

function getToken() {
    return localStorage.getItem("access_token");
}

async function apiFetch(path, options = {}) {
    const token = getToken();
    const headers = { ...(options.headers || {}) };
    if (token) {
        headers["Authorization"] = `Bearer ${token}`;
    }

    const response = await fetch(path, { ...options, headers });
    if (response.status === 401) {
        localStorage.removeItem("access_token");
        window.location.href = "/login";
        throw new Error("Unauthorized");
    }
    return response;
}

async function loadSensors() {
    try {
        const response = await apiFetch("/api/sensors");
        const data = await response.json();

        document.getElementById("lightLevel").textContent =
            Number(data.light_level).toFixed(1) + " lux";
        document.getElementById("motionStatus").textContent =
            data.motion_detected ? "Detected" : "No Movement";
        document.getElementById("roomStatus").textContent =
            data.room_status || "Monitored";
    } catch (error) {
        console.log("Could not load sensor information", error);
    }
}

async function loadLights() {
    try {
        const response = await apiFetch("/api/lights");
        const data = await response.json();

        currentPowerState = Boolean(data.power);
        currentAutoState = Boolean(data.auto_mode);

        document.getElementById("powerButton").textContent =
            currentPowerState ? "Turn Off" : "Turn On";

        const autoBtn = document.getElementById("autoModeButton");
        autoBtn.textContent = currentAutoState ? "Auto: ON" : "Auto: OFF";
        autoBtn.className = currentAutoState ? "active-toggle" : "secondary-btn";

        const slider = document.getElementById("brightness");
        if (document.activeElement !== slider) {
            slider.value = data.brightness;
            document.getElementById("brightnessValue").textContent =
                data.brightness + "%";
        }

        document.getElementById("colour").value = data.colour;
    } catch (error) {
        console.log("Could not load lighting settings", error);
    }
}

async function loadHistory() {
    try {
        const response = await apiFetch("/api/sensors/history");
        const rows = await response.json();
        const tbody = document.getElementById("historyBody");
        tbody.innerHTML = "";

        if (!rows.length) {
            const tr = document.createElement("tr");
            const td = document.createElement("td");
            td.colSpan = 4;
            td.textContent = "No readings logged yet.";
            tr.appendChild(td);
            tbody.appendChild(tr);
            return;
        }

        rows.forEach((r) => {
            const tr = document.createElement("tr");
            const cells = [
                r.timestamp || "--",
                Number(r.light_level).toFixed(1) + " lux",
                r.motion_detected ? "Detected" : "None",
                r.room_status || "Monitored",
            ];
            cells.forEach((text) => {
                const td = document.createElement("td");
                td.textContent = text;
                tr.appendChild(td);
            });
            tbody.appendChild(tr);
        });
    } catch (error) {
        console.log("Could not load sensor history", error);
    }
}

async function togglePower() {
    await apiFetch(`/api/lights/power/${!currentPowerState}`, { method: "PUT" });
    loadLights();
}

async function toggleAutoMode() {
    await apiFetch(`/api/lights/auto/${!currentAutoState}`, { method: "PUT" });
    loadLights();
}

function updateBrightnessValue() {
    const brightness = document.getElementById("brightness").value;
    document.getElementById("brightnessValue").textContent = brightness + "%";
}

async function changeBrightness() {
    const brightness = document.getElementById("brightness").value;
    await apiFetch(`/api/lights/brightness/${brightness}`, { method: "PUT" });
    loadLights();
}

async function changeColour() {
    const colour = document.getElementById("colour").value;
    await apiFetch(`/api/lights/colour/${colour}`, { method: "PUT" });
    loadLights();
}

async function logout() {
    localStorage.removeItem("access_token");
    await fetch("/api/user/logout", { method: "POST" });
    window.location.href = "/login";
}

loadSensors();
loadLights();
loadHistory();
setInterval(() => {
    loadSensors();
    loadLights();
    loadHistory();
}, 3000);