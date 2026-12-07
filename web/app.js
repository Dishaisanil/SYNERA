import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { createHumanBody } from "./humanModel.js";
import { createPersonalDashboard } from "./personalDashboard.js";

const API = "http://127.0.0.1:8000";
const $ = id => document.getElementById(id);

const HEX = {
    green: 0x3f9d78,
    yellow: 0xe0a526,
    red: 0xb3122b
};

const CSS = {
    green: "#3f9d78",
    yellow: "#e0a526",
    red: "#b3122b"
};

const WORD = {
    green: "Thriving",
    yellow: "Needs attention",
    red: "Under strain"
};

const META = {
    heart: { n: "Heart", i: "❤️", doc: "cardiologist" },
    lungs: { n: "Lungs", i: "🫁", doc: "pulmonologist" },
    brain: { n: "Brain", i: "🧠", doc: "neurologist" },
    spine: { n: "Spine", i: "🦴", doc: "orthopedic" },
    muscles: { n: "Muscles", i: "💪", doc: "physiotherapist" },
    gut: { n: "Digestion", i: "🍽️", doc: "gastroenterologist" }
};

const SYSTEM_KEYS = Object.keys(META);

let twin = null;
let selected = null;
let hr = 72;
let view = 0;
let targetY = 0;
let loadingTwin = false;
let sensorConnected = false;
let lastState = null;
let personalDashboard = null;

async function apiRequest(url, options = {}) {
    const response = await fetch(API + url, {
        ...options,
        headers: {
            ...(options.headers || {})
        }
    });

    if (!response.ok) {
        throw new Error(`API error: ${response.status}`);
    }

    return response.json();
}

function setText(id, value) {
    const element = $(id);
    if (element) element.textContent = value;
}

function safeNumber(value, fallback = 0) {
    const number = Number(value);
    return Number.isFinite(number) ? number : fallback;
}

function createElement(tag, className, text) {
    const element = document.createElement(tag);

    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;

    return element;
}

/* ===============================
   3D HUMAN BODY
================================ */

const H = 3.6;
const viewer = $("viewer");
const organTooltip = $("organTooltip");

let scene = null;
let camera = null;
let renderer = null;
let controls = null;
let body = null;
let humanModel = null;

const parts = [];

function initialize3D() {
    if (!viewer) {
        console.error("3D viewer element not found.");
        return;
    }

    scene = new THREE.Scene();

    camera = new THREE.PerspectiveCamera(36, 1, 0.1, 100);
    camera.position.set(0, 2.05, 7.6);

    renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true
    });

    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    viewer.appendChild(renderer.domElement);

    controls = new OrbitControls(camera, renderer.domElement);
    controls.target.set(0, H * 0.5, 0);
    controls.enablePan = false;
    controls.enableDamping = true;
    controls.dampingFactor = 0.06;
    controls.minDistance = 3.8;
    controls.maxDistance = 11.5;
    controls.minPolarAngle = Math.PI * 0.22;
    controls.maxPolarAngle = Math.PI * 0.68;
    controls.autoRotate = true;
    controls.autoRotateSpeed = 1.6;

    scene.add(new THREE.AmbientLight(0xffffff, 1.05));

    const key = new THREE.DirectionalLight(0xffffff, 1.45);
    key.position.set(3, 6, 5);
    scene.add(key);

    const rim = new THREE.DirectionalLight(0x66e8d8, 1.15);
    rim.position.set(-4, 3.5, -5);
    scene.add(rim);

    const fill = new THREE.DirectionalLight(0x88b4ff, 0.65);
    fill.position.set(0, -2, 4);
    scene.add(fill);

    body = new THREE.Group();
    scene.add(body);

    resize3D();
    loadBody();
    animate();
}

function resize3D() {
    if (!viewer || !renderer || !camera) return;

    const width = viewer.clientWidth;
    const height = viewer.clientHeight;

    if (!width || !height) return;

    renderer.setSize(width, height);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
}

window.addEventListener("resize", resize3D);

/* ===============================
   3D HUMAN MODEL
================================ */

function loadBody() {
    parts.length = 0;
    body.clear();

    humanModel = createHumanBody(H);
    body.add(humanModel.group);
    parts.push(...humanModel.parts);

    recolor();
    resize3D();

    const loading = $("loading");
    if (loading) loading.remove();

    console.log("3D anatomical human body model initialized.");
}

function recolor() {
    if (!twin || !humanModel) return;
    humanModel.updateColors(twin, selected, HEX);
}

/* ===============================
   3D ROTATION
================================ */

function turn(direction) {
    view = (view + direction + 3) % 3;
    targetY += direction * (Math.PI * 2 / 3);
    setText("pg", "0" + (view + 1));
}

$("rotL")?.addEventListener("click", () => turn(-1));
$("rotR")?.addEventListener("click", () => turn(1));

function animate(time = 0) {
    requestAnimationFrame(animate);

    if (!renderer || !scene || !camera || !body) return;

    body.rotation.y += (targetY - body.rotation.y) * 0.08;

    if (humanModel) {
        humanModel.updateHeartbeat(time, hr);
    }

    controls.update();
    renderer.render(scene, camera);
}

/* ===============================
   ORGAN HOVER & CLICKING
================================ */

if (viewer) {
    const raycaster = new THREE.Raycaster();
    const mouse = new THREE.Vector2();
    let pointerDown = null;

    function hitOrgan(clientX, clientY) {
        if (!renderer || !camera || parts.length === 0) return null;

        const rect = renderer.domElement.getBoundingClientRect();
        mouse.x = ((clientX - rect.left) / rect.width) * 2 - 1;
        mouse.y = -((clientY - rect.top) / rect.height) * 2 + 1;

        raycaster.setFromCamera(mouse, camera);
        const hits = raycaster.intersectObjects(parts, false);
        return hits.length > 0 ? hits[0].object.userData.system : null;
    }

    viewer.addEventListener("pointerdown", event => {
        pointerDown = [event.clientX, event.clientY];
        if (controls) controls.autoRotate = false;
    });

    viewer.addEventListener("pointermove", event => {
        if (pointerDown) {
            if (organTooltip) organTooltip.hidden = true;
            return;
        }

        const system = hitOrgan(event.clientX, event.clientY);
        if (system && META[system]) {
            viewer.style.cursor = "pointer";
            if (organTooltip) {
                const rect = viewer.getBoundingClientRect();
                const scoreText = twin?.[system] ? ` · ${twin[system].score}/100` : "";
                organTooltip.textContent = `${META[system].i} ${META[system].n}${scoreText}`;
                organTooltip.style.left = `${Math.min(rect.width - 140, Math.max(12, event.clientX - rect.left + 12))}px`;
                organTooltip.style.top = `${Math.max(12, event.clientY - rect.top - 34)}px`;
                organTooltip.hidden = false;
            }
        } else {
            viewer.style.cursor = "grab";
            if (organTooltip) organTooltip.hidden = true;
        }
    });

    viewer.addEventListener("pointerleave", () => {
        viewer.style.cursor = "default";
        if (organTooltip) organTooltip.hidden = true;
    });

    viewer.addEventListener("pointerup", event => {
        if (!pointerDown) return;

        const distance = Math.hypot(
            event.clientX - pointerDown[0],
            event.clientY - pointerDown[1]
        );

        pointerDown = null;

        if (distance > 5) return;

        const system = hitOrgan(event.clientX, event.clientY);
        if (system) {
            selectPart(system, false);
        }
    });
}
/* ===============================
   SYSTEM CARDS
================================ */

function buildCats() {
    const grid = $("catGrid");

    if (!grid || !twin) return;

    grid.innerHTML = "";

    SYSTEM_KEYS.forEach(key => {
        const system = twin[key];

        const button = createElement("button", "arch");
        button.type = "button";
        button.dataset.sys = key;

        const top = createElement("div", "arch-top");
        const icon = createElement("span", "ico", META[key].i);
        const ring = createElement("span", "ring", `${system.score}/100`);

        const color = CSS[system.color] || CSS.green;
        ring.style.color = color;
        ring.style.borderColor = `${color}55`;
        ring.style.background = `${color}1f`;

        top.append(icon, ring);

        const label = createElement(
            "span",
            "lbl",
            META[key].n + " →"
        );

        button.append(top, label);

        button.addEventListener("click", () => {
            selectPart(key, true);
        });

        grid.appendChild(button);
    });
}

function refreshCats() {
    document.querySelectorAll(".arch").forEach(button => {
        const key = button.dataset.sys;
        const system = twin?.[key];

        if (!system) return;

        const ring = button.querySelector(".ring");

        if (ring) {
            const color = CSS[system.color] || CSS.green;
            ring.style.color = color;
            ring.style.borderColor = `${color}55`;
            ring.style.background = `${color}1f`;
            ring.textContent = `${system.score}/100`;
        }

        button.classList.toggle("sel", key === selected);
    });
}

/* ===============================
   SELECT BODY SYSTEM
================================ */

function selectPart(system, scroll = false) {
    if (!twin || !META[system] || !twin[system]) return;

    selected = system;

    recolor();
    renderInsight();
    refreshCats();

    const doctors = $("doctors");

    if (doctors) {
        doctors.innerHTML = "";
    }

    if (scroll) {
        $("insight")?.scrollIntoView({
            behavior: "smooth"
        });
    }
}

/* ===============================
   SYSTEM INSIGHTS
================================ */

function renderInsight() {
    if (!twin || !selected) return;

    const system = twin[selected];
    const meta = META[selected];

    setText("partIcon", meta.i);
    setText("partName", meta.n);
    setText("score", system.score);
    setText("status", WORD[system.color] || "Unknown");

    const score = $("score");
    const status = $("status");

    if (score) {
        score.style.color =
            CSS[system.color] || CSS.green;
    }

    if (status) {
        status.style.color =
            CSS[system.color] || CSS.green;
    }

    const orb = $("orb");

    if (orb) {
        const orbColor = CSS[system.color] || CSS.green;
        orb.style.borderColor = `${orbColor}66`;
        orb.style.background = `${orbColor}14`;
        orb.style.boxShadow =
            `0 0 0 6px ${orbColor}1a, 0 0 42px ${orbColor}30`;
    }

    const causes = $("causes");

    if (causes) {
        causes.innerHTML = "";

        if (system.causes && system.causes.length > 0) {
            system.causes.forEach(reason => {
                const item = createElement("li", "", reason);
                causes.appendChild(item);
            });
        } else {
            const item = createElement(
                "li",
                "empty",
                `No negative factors identified in today's demo data for ${meta.n}.`
            );

            causes.appendChild(item);
        }
    }

    const askBtn = $("askBtn");
    const docBtn = $("docBtn");

    if (askBtn) askBtn.disabled = false;
    if (docBtn) docBtn.disabled = false;

    const pick = $("pick");

    if (pick) {
        pick.hidden = false;
        pick.textContent =
            `${meta.i} ${meta.n} · ${system.score}/100 · See why`;
    }
}

/* ===============================
   OVERALL WELLNESS SCORE
================================ */

function renderOverall() {
    if (!twin) return;

    const score = safeNumber(twin.overall_score, 0);

    setText("navScore", score);
    setText("overallScore", score);

    let message = "Informational estimate from available & simulated inputs (not a diagnosis).";

    if (score < 50) {
        message = "Several tracked indicators show potential strain — review insights below.";
    } else if (score < 75) {
        message = "Some tracked lifestyle or sensor factors may benefit from attention.";
    }

    setText("overallStatus", message);
}

/* ===============================
   HEALTH ALERTS
================================ */

function renderAlerts() {
    if (!twin) return;

    const container = $("alertsList");

    if (!container) return;

    const sensorAlerts = Array.isArray(twin.alerts) ? twin.alerts : [];
    const personalAlerts = personalDashboard?.getDashboard?.()?.alerts || [];
    const alerts = [...personalAlerts, ...sensorAlerts];

    const count = alerts.length;

    setText(
        "alertCount",
        `${count} ${count === 1 ? "Alert" : "Alerts"}`
    );

    container.innerHTML = "";

    if (count === 0) {
        const empty = createElement(
            "div",
            "empty-alert",
            "No abnormal readings reported. Continue monitoring your readings."
        );

        container.appendChild(empty);
        return;
    }

    alerts.forEach(alert => {
        const card = createElement(
            "div",
            `alert ${alert.type === "critical" ? "critical" : "warning"}`
        );

        const heading = createElement(
            "h4",
            "",
            `${alert.type === "critical" ? "🚨" : "⚠️"} ${alert.sensor || "Health Alert"}`
        );

        const value = createElement(
            "p",
            "alert-value",
            `Reading: ${alert.value}`
        );

        const message = createElement(
            "p",
            "alert-message",
            alert.message || "Please recheck this reading."
        );

        card.append(heading, value, message);
        container.appendChild(card);
    });
}

/* ===============================
   LOAD DIGITAL TWIN
================================ */

async function loadTwin() {
    if (loadingTwin) return;

    loadingTwin = true;

    try {
        const data = await apiRequest("/twin");

        const valid = SYSTEM_KEYS.every(
            key => data[key] &&
                typeof data[key].score === "number"
        );

        if (!valid) {
            throw new Error("Invalid digital twin response.");
        }

        twin = data;

        const grid = $("catGrid");

        if (grid && !grid.children.length) {
            buildCats();
        }

        recolor();
        refreshCats();
        renderOverall();
        renderAlerts();
        personalDashboard?.renderSystemsChart?.();

        if (!selected) {
            selectPart("heart", false);
        } else {
            renderInsight();
        }

    } catch (error) {
        console.error("Digital twin loading error:", error);

        setText(
            "overallStatus",
            "Unable to load digital twin data."
        );

    } finally {
        loadingTwin = false;
    }
}

/* ===============================
   DAILY LOG
================================ */

const LOG_UNITS = {
    sleep: " hrs",
    water: " L",
    sitting: " hrs",
    stress: " / 10",
    workout: " hrs",
    protein: " g"
};

const LOG_FIELDS = Object.keys(LOG_UNITS);

LOG_FIELDS.forEach(key => {
    const input = $(key);

    if (!input) return;

    input.addEventListener("input", () => {
        setText("v_" + key, input.value + LOG_UNITS[key]);
    });

    input.addEventListener("change", async () => {
        const value = Number(input.value);

        try {
            await apiRequest("/log", {
                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    [key]: value
                })
            });

            await loadTwin();
            await personalDashboard?.refresh?.();

        } catch (error) {
            console.error("Lifestyle update failed:", error);

            setText(
                "overallStatus",
                "Unable to save lifestyle data."
            );
        }
    });
});

/* ===============================
   LIVE VITALS
================================ */

async function pollVitals() {
    try {
        const data = await apiRequest("/state");

        lastState = data;

        hr = safeNumber(data.hr, 72);

        setText("hr", data.hr);
        setText("spo2", data.spo2);
        setText("steps", data.steps);

        sensorConnected = true;

        setText(
            "sensorStatus",
            "● Backend connected · readings may be simulated"
        );

        const status = $("sensorStatus");

        if (status) {
            status.style.color = CSS.green;
            status.classList.add("connected");
            status.classList.remove("disconnected");
        }

        await loadTwin();

    } catch (error) {
        console.error("Sensor data unavailable:", error);

        sensorConnected = false;

        setText(
            "sensorStatus",
            "● Backend disconnected"
        );

        const status = $("sensorStatus");

        if (status) {
            status.style.color = CSS.red;
            status.classList.add("disconnected");
            status.classList.remove("connected");
        }
    }
}

pollVitals();
setInterval(pollVitals, 5000);
/* ===============================
   VOICE RECOGNITION
================================ */

const voiceBtn = $("voiceBtn");
const messageInput = $("msg");

const SpeechRecognition =
    window.SpeechRecognition ||
    window.webkitSpeechRecognition;

let recognition = null;
let isListening = false;

if (SpeechRecognition && voiceBtn) {

    recognition = new SpeechRecognition();

    recognition.lang = "en-IN";
    recognition.continuous = false;
    recognition.interimResults = false;

    voiceBtn.addEventListener("click", () => {

        if (isListening) {
            recognition.stop();
            return;
        }

        try {
            recognition.start();
        } catch (error) {
            console.error("Could not start microphone:", error);
        }

    });

    recognition.onstart = () => {

        isListening = true;

        voiceBtn.textContent = "🔴";
        voiceBtn.classList.add("listening");

    };

    recognition.onresult = event => {

        const transcript =
            event.results[0][0].transcript;

        messageInput.value = transcript;
        messageInput.focus();

    };

    recognition.onerror = event => {

        console.error("Voice recognition error:", event.error);

        if (event.error === "not-allowed") {
            alert("Please allow microphone access in your browser.");
        } else if (event.error !== "no-speech") {
            alert("Voice recognition failed. Please try again.");
        }

    };

    recognition.onend = () => {

        isListening = false;

        voiceBtn.textContent = "🎙️";
        voiceBtn.classList.remove("listening");

    };

} else if (voiceBtn) {

    voiceBtn.disabled = true;
    voiceBtn.title =
        "Voice recognition is not supported in this browser.";

}

/* ===============================
   AI CHATBOT
================================ */

function bubble(message, who) {

    const container = $("messages");

    if (!container) return null;

    const element = createElement(
        "div",
        "bubble " + who,
        message
    );

    container.appendChild(element);

    container.scrollTop = container.scrollHeight;

    return element;
}

async function ask(message) {

    if (!message.trim()) return;

    $("chat")?.scrollIntoView({
        behavior: "smooth"
    });

    bubble(message, "user");

    const waiting = bubble(
        "Thinking...",
        "bot"
    );

    const sendButton = $("send");

    if (sendButton) {
        sendButton.disabled = true;
    }

    try {

        const response = await apiRequest("/chat", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({

                message: message,

                part: selected

            })

        });

        if (waiting) {

            waiting.textContent =
                response.reply ||
                "No response received.";

        }

    } catch (error) {

        console.error("Chat error:", error);

        if (waiting) {

            waiting.textContent =
                "Unable to connect to the AI assistant. Please try again.";

        }

    } finally {

        if (sendButton) {
            sendButton.disabled = false;
        }

    }

}

/* ===============================
   SEND CHAT MESSAGE
================================ */

$("send")?.addEventListener("click", () => {

    const input = $("msg");

    const message = input?.value.trim();

    if (!message) return;

    input.value = "";

    ask(message);

});

$("msg")?.addEventListener("keydown", event => {

    if (event.key === "Enter") {

        event.preventDefault();

        $("send")?.click();

    }

});

/* ===============================
   ASK AI ABOUT SELECTED ORGAN
================================ */

$("askBtn")?.addEventListener("click", () => {

    if (!selected) return;

    ask(
        `Explain what is happening in my ${META[selected].n} and give me practical recommendations based on my digital twin data.`
    );

});

/* ===============================
   NEARBY DOCTOR FINDER
================================ */

function renderDoctorsList(container, results) {
    container.innerHTML = "";

    if (!Array.isArray(results) || results.length === 0) {
        container.appendChild(
            createElement(
                "div",
                "doc",
                "No nearby healthcare facilities found for that location. Try searching a nearby city."
            )
        );
        renderCitySearchFallback(container);
        return;
    }

    results.forEach(doctor => {
        const card = createElement("div", "doc");
        const info = createElement("div", "doc-info");

        const name = createElement("b", "", doctor.name);
        info.appendChild(name);

        const metaParts = [];
        if (doctor.specialty) metaParts.push(doctor.specialty);
        if (doctor.area) metaParts.push(doctor.area);
        if (Number.isFinite(doctor.distance_km)) {
            metaParts.push(`${doctor.distance_km} km away`);
        }

        if (metaParts.length > 0) {
            info.appendChild(createElement("span", "doc-meta", metaParts.join(" · ")));
        }

        card.appendChild(info);

        if (Number.isFinite(doctor.lat) && Number.isFinite(doctor.lon)) {
            const link = document.createElement("a");
            link.textContent = "Navigate →";
            link.href = `https://www.google.com/maps/dir/?api=1&destination=${doctor.lat},${doctor.lon}`;
            link.target = "_blank";
            link.rel = "noopener noreferrer";
            card.appendChild(link);
        }

        container.appendChild(card);
    });
}

async function fetchDoctors(container, queryParams) {
    container.innerHTML = "";
    container.appendChild(
        createElement("div", "doc", "Finding nearby healthcare facilities...")
    );

    try {
        const results = await apiRequest("/doctors?" + queryParams.toString());
        renderDoctorsList(container, results);
    } catch (error) {
        console.error("Doctor finder error:", error);
        container.innerHTML = "";
        container.appendChild(
            createElement("div", "doc", "Unable to reach doctor search service. Please try searching by city:")
        );
        renderCitySearchFallback(container);
    }
}

function renderCitySearchFallback(container) {
    const form = createElement("form", "doc-city-form");

    const input = document.createElement("input");
    input.type = "text";
    input.placeholder = "Enter city or area (e.g. Bengaluru, Mumbai, New York)";
    input.required = true;

    const submit = document.createElement("button");
    submit.type = "submit";
    submit.textContent = "Search";

    form.append(input, submit);

    form.addEventListener("submit", event => {
        event.preventDefault();
        const city = input.value.trim();
        if (!city || !selected) return;

        const params = new URLSearchParams({
            city,
            specialty: META[selected].doc
        });
        fetchDoctors(container, params);
    });

    container.appendChild(form);
}

$("docBtn")?.addEventListener("click", () => {

    if (!selected) return;

    const container = $("doctors");

    if (!container) return;

    container.innerHTML = "";

    container.appendChild(
        createElement(
            "div",
            "doc",
            "Finding nearby healthcare facilities..."
        )
    );

    if (!navigator.geolocation) {
        container.innerHTML = "";
        container.appendChild(
            createElement("div", "doc", "Browser geolocation unavailable. Enter your city to search:")
        );
        renderCitySearchFallback(container);
        return;
    }

    navigator.geolocation.getCurrentPosition(

        async position => {
            const params = new URLSearchParams({
                lat: position.coords.latitude,
                lon: position.coords.longitude,
                specialty: META[selected].doc
            });
            await fetchDoctors(container, params);
        },

        error => {
            console.error("Location error:", error);
            container.innerHTML = "";
            container.appendChild(
                createElement(
                    "div",
                    "doc",
                    "Location permission denied or unavailable. Enter your city to find nearby doctors:"
                )
            );
            renderCitySearchFallback(container);
        },

        {
            enableHighAccuracy: false,
            timeout: 8000,
            maximumAge: 60000
        }

    );

});

/* ===============================
   START APPLICATION
================================ */

personalDashboard = createPersonalDashboard({
    apiRequest,
    getTwin: () => twin,
    getState: () => lastState,
    onAlertsUpdated: () => renderAlerts()
});

initialize3D();

loadTwin().then(() => {
    personalDashboard.refresh().then(() => {
        renderAlerts();
    });
});

console.log("SYNERA BodyTwin application initialized.");