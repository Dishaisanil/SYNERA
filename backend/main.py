
import os
import re
import math
import time
import uuid
import logging
from datetime import date, datetime, timezone
from pathlib import Path
from threading import Lock, Thread
from typing import Literal

import requests
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from google import genai

from backend.engine import compute_twin
from backend.health_profile import (
    build_personalized_dashboard,
    load_profile,
    reset_profile,
    save_profile,
)


# ================= CONFIGURATION =================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env", encoding="utf-8-sig")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

app = FastAPI(
    title="SYNERA BodyTwin API",
    description="AI-powered Human Digital Twin and Health Monitoring",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)


# ================= HEALTH DATA =================

STATE = {
    "sleep": 7,
    "water": 2.5,
    "sitting": 4,
    "steps": 6000,
    "stress": 3,
    "workout": 3,
    "protein": 80,
    "hr": 72,
    "spo2": 98,
    "hw_bpm": None,
    "hw_spo2": None,
    "x": None,
    "y": None,
    "z": None,
    "accel_magnitude": None,
    "hardware_status": "Connecting to ESP32 hardware...",
    "hardware_connected": False,
    "hardware_url": os.getenv("HARDWARE_URL", "http://10.178.14.90/data"),
    "hardware_last_updated": None,
    "hardware_error": None
}

state_lock = Lock()
_hw_fetch_lock = Lock()
_hw_last_poll_ts = 0.0


# ================= DATA VALIDATION =================

class StateUpdate(BaseModel):

    sleep: float | None = Field(default=None, ge=0, le=24)
    water: float | None = Field(default=None, ge=0, le=30)
    sitting: float | None = Field(default=None, ge=0, le=24)
    steps: int | None = Field(default=None, ge=0, le=100000)
    stress: float | None = Field(default=None, ge=0, le=10)
    workout: float | None = Field(default=None, ge=0, le=24)
    protein: float | None = Field(default=None, ge=0, le=500)
    hr: int | None = Field(default=None, ge=30, le=250)
    spo2: int | None = Field(default=None, ge=50, le=100)

    model_config = {
        "extra": "forbid"
    }


class ChatRequest(BaseModel):

    message: str = Field(min_length=1, max_length=2000)
    part: str | None = Field(default=None, max_length=100)


class ProfileUpdate(BaseModel):

    gender: Literal["male", "female", "prefer_not_to_say"] | None = None
    display_name: str | None = Field(default=None, max_length=60)
    age: int | None = Field(default=None, ge=10, le=120)
    onboarded: bool | None = None

    # Female menstrual settings
    lmp_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    cycle_length: int | None = Field(default=None, ge=18, le=60)
    period_duration: int | None = Field(default=None, ge=1, le=15)
    show_fertile_window: bool | None = None
    reminder_days_before: int | None = Field(default=None, ge=0, le=14)

    # Male / general tracking settings
    height_cm: float | None = Field(default=None, ge=80, le=260)
    weight_kg: float | None = Field(default=None, ge=20, le=350)
    systolic_bp: int | None = Field(default=None, ge=60, le=260)
    diastolic_bp: int | None = Field(default=None, ge=30, le=180)
    activity_goal_steps: int | None = Field(default=None, ge=1000, le=50000)
    sleep_goal_hrs: float | None = Field(default=None, ge=4, le=14)


class PeriodLogEntry(BaseModel):

    start_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    duration: int = Field(default=5, ge=1, le=15)
    flow: Literal["light", "moderate", "heavy", "unusually_heavy"] = "moderate"
    note: str = Field(default="", max_length=300)


class SymptomLogEntry(BaseModel):

    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    symptoms: list[
        Literal[
            "cramps",
            "headaches",
            "mood_changes",
            "fatigue",
            "irregular_bleeding",
            "heavy_bleeding",
            "severe_pain",
            "fainting"
        ]
    ] = Field(default_factory=list)
    flow: Literal["none", "light", "moderate", "heavy", "unusually_heavy"] = "none"
    note: str = Field(default="", max_length=300)


class HardwareConfig(BaseModel):

    url: str = Field(min_length=7, max_length=250)


def _normalize_hw_url(url: str) -> str:
    clean = url.strip().rstrip("/")
    if not clean.startswith(("http://", "https://")):
        clean = "http://" + clean
    if not clean.endswith("/data"):
        clean = clean + "/data"
    return clean


def poll_hardware_once(force: bool = False):
    global _hw_last_poll_ts

    now = time.monotonic()
    if not force and (now - _hw_last_poll_ts) < 1.5:
        return

    with _hw_fetch_lock:
        now = time.monotonic()
        if not force and (now - _hw_last_poll_ts) < 1.5:
            return
        _hw_last_poll_ts = now

        with state_lock:
            hw_url = STATE["hardware_url"]

        try:
            resp = requests.get(hw_url, timeout=2.0)
            resp.raise_for_status()
            payload = resp.json()

            raw_bpm = payload.get("bpm")
            raw_spo2 = payload.get("spo2")
            raw_x = payload.get("x")
            raw_y = payload.get("y")
            raw_z = payload.get("z")
            hw_status = str(payload.get("status") or "Monitoring readings").strip()

            bpm_val = float(raw_bpm) if raw_bpm is not None else 0.0
            spo2_val = int(round(float(raw_spo2))) if raw_spo2 is not None else 0
            x_val = round(float(raw_x), 2) if raw_x is not None else None
            y_val = round(float(raw_y), 2) if raw_y is not None else None
            z_val = round(float(raw_z), 2) if raw_z is not None else None

            mag_val = None
            if x_val is not None and y_val is not None and z_val is not None:
                mag_val = round(math.sqrt(x_val ** 2 + y_val ** 2 + z_val ** 2), 2)

            with state_lock:
                STATE["hardware_connected"] = True
                STATE["hardware_error"] = None
                STATE["hardware_status"] = hw_status
                STATE["hardware_last_updated"] = datetime.now(timezone.utc).isoformat()
                STATE["hw_bpm"] = round(bpm_val, 1) if bpm_val > 0 else None
                STATE["hw_spo2"] = spo2_val if spo2_val > 0 else None
                STATE["x"] = x_val
                STATE["y"] = y_val
                STATE["z"] = z_val
                STATE["accel_magnitude"] = mag_val

                # Feed valid live readings into twin HR / SpO2
                if 30 <= bpm_val <= 250:
                    STATE["hr"] = int(round(bpm_val))
                if 50 <= spo2_val <= 100:
                    STATE["spo2"] = spo2_val

        except Exception as err:
            with state_lock:
                STATE["hardware_connected"] = False
                STATE["hardware_error"] = str(err)[:160]
                STATE["hardware_status"] = "Hardware connection lost. Check ESP32 Wi-Fi."


def _hardware_poller_loop():
    while True:
        poll_hardware_once(force=True)
        time.sleep(2.0)


@app.on_event("startup")
def start_hardware_poller():
    poll_hardware_once(force=True)
    t = Thread(target=_hardware_poller_loop, daemon=True)
    t.start()


def get_state():

    with state_lock:
        return STATE.copy()


def update_state(data: StateUpdate):

    updates = data.model_dump(
        exclude_unset=True,
        exclude_none=True
    )

    with state_lock:
        STATE.update(updates)
        return STATE.copy()


# ================= HOME =================

@app.get("/")
def home():

    return {
        "status": "online",
        "application": "SYNERA BodyTwin",
        "message": "Health monitoring API is running"
    }


# ================= HEALTH STATE =================

@app.get("/state")
def state():
    poll_hardware_once()
    return get_state()


@app.get("/hardware")
def hardware_status():
    poll_hardware_once()
    s = get_state()
    return {
        "connected": s["hardware_connected"],
        "url": s["hardware_url"],
        "bpm": s["hw_bpm"],
        "spo2": s["hw_spo2"],
        "x": s["x"],
        "y": s["y"],
        "z": s["z"],
        "accel_magnitude": s["accel_magnitude"],
        "status": s["hardware_status"],
        "last_updated": s["hardware_last_updated"],
        "error": s["hardware_error"]
    }


@app.post("/hardware/config")
def update_hardware_config(body: HardwareConfig):
    new_url = _normalize_hw_url(body.url)
    with state_lock:
        STATE["hardware_url"] = new_url
    poll_hardware_once(force=True)
    return get_state()


# ================= DIGITAL TWIN =================

@app.get("/twin")
def get_twin():

    try:
        current_state = get_state()

        return compute_twin(current_state)

    except Exception:

        logger.exception("Digital twin calculation failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to calculate digital twin data"
        )


# ================= LIFESTYLE LOGS =================

@app.post("/log")
def log(data: StateUpdate):

    try:

        current_state = update_state(data)

        return compute_twin(current_state)

    except Exception:

        logger.exception("Lifestyle log update failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to update lifestyle data"
        )


# ================= HARDWARE SENSOR DATA =================

@app.post("/sensor")
def sensor(data: StateUpdate):

    current_state = update_state(data)

    return {
        "success": True,
        "message": "Sensor data updated successfully",
        "state": current_state,
        "twin": compute_twin(current_state)
    }


# ================= PERSONALIZED PROFILE & CYCLE TRACKING =================

def _profile_response(profile: dict, current_state: dict) -> dict:
    dashboard = build_personalized_dashboard(profile, current_state)
    return {
        "profile": {
            "gender": profile.get("gender"),
            "display_name": profile.get("display_name") or "",
            "age": profile.get("age"),
            "onboarded": bool(profile.get("onboarded")),
            "female_settings": {
                "lmp_date": (profile.get("female") or {}).get("lmp_date"),
                "cycle_length": (profile.get("female") or {}).get("cycle_length", 28),
                "period_duration": (profile.get("female") or {}).get("period_duration", 5),
                "show_fertile_window": (profile.get("female") or {}).get("show_fertile_window", True),
                "reminder_days_before": (profile.get("female") or {}).get("reminder_days_before", 3)
            }
        },
        "dashboard": dashboard
    }


@app.get("/profile")
def get_profile():
    profile = load_profile()
    current_state = get_state()
    return _profile_response(profile, current_state)


@app.post("/profile")
def update_profile_endpoint(body: ProfileUpdate):
    profile = load_profile()
    updates = body.model_dump(exclude_unset=True)

    for field in ("gender", "display_name", "age", "onboarded"):
        if field in updates:
            profile[field] = updates[field]

    if body.gender is not None:
        profile["onboarded"] = True

    female_fields = (
        "lmp_date",
        "cycle_length",
        "period_duration",
        "show_fertile_window",
        "reminder_days_before",
    )
    for field in female_fields:
        if field in updates:
            profile["female"][field] = updates[field]

    target_section = "male" if (profile.get("gender") == "male") else "general"
    metric_fields = (
        "height_cm",
        "weight_kg",
        "systolic_bp",
        "diastolic_bp",
        "activity_goal_steps",
        "sleep_goal_hrs",
    )
    for field in metric_fields:
        if field in updates and field in profile[target_section]:
            profile[target_section][field] = updates[field]
        elif field in updates and target_section == "male":
            profile["male"][field] = updates[field]

    today_str = date.today().isoformat()
    if target_section == "male" and updates.get("weight_kg") is not None:
        wh = [w for w in profile["male"].get("weight_history", []) if w.get("date") != today_str]
        wh.append({"date": today_str, "weight_kg": updates["weight_kg"]})
        profile["male"]["weight_history"] = wh[-30:]

    if target_section == "male" and updates.get("systolic_bp") is not None and updates.get("diastolic_bp") is not None:
        bph = [b for b in profile["male"].get("bp_history", []) if b.get("date") != today_str]
        bph.append({
            "date": today_str,
            "systolic": updates["systolic_bp"],
            "diastolic": updates["diastolic_bp"]
        })
        profile["male"]["bp_history"] = bph[-30:]

    saved = save_profile(profile)
    return _profile_response(saved, get_state())


@app.delete("/profile")
def delete_profile_endpoint():
    fresh = reset_profile()
    return _profile_response(fresh, get_state())


@app.post("/cycle/period")
def log_period(entry: PeriodLogEntry):
    profile = load_profile()
    periods = profile["female"].get("logged_periods", [])
    periods = [p for p in periods if p.get("start_date") != entry.start_date]
    periods.append({
        "id": uuid.uuid4().hex[:10],
        "start_date": entry.start_date,
        "duration": entry.duration,
        "flow": entry.flow,
        "note": entry.note.strip()
    })
    periods.sort(key=lambda p: p["start_date"])
    profile["female"]["logged_periods"] = periods[-36:]

    if not profile["female"].get("lmp_date") or entry.start_date >= profile["female"]["lmp_date"]:
        profile["female"]["lmp_date"] = entry.start_date

    saved = save_profile(profile)
    return _profile_response(saved, get_state())


@app.delete("/cycle/period/{entry_id}")
def delete_period(entry_id: str):
    profile = load_profile()
    periods = profile["female"].get("logged_periods", [])
    profile["female"]["logged_periods"] = [p for p in periods if p.get("id") != entry_id]
    saved = save_profile(profile)
    return _profile_response(saved, get_state())


@app.post("/cycle/symptom")
def log_symptom(entry: SymptomLogEntry):
    profile = load_profile()
    logs = profile["female"].get("symptom_logs", [])
    logs = [s for s in logs if s.get("date") != entry.date]
    logs.append({
        "id": uuid.uuid4().hex[:10],
        "date": entry.date,
        "symptoms": entry.symptoms,
        "flow": entry.flow,
        "note": entry.note.strip()
    })
    logs.sort(key=lambda s: s["date"], reverse=True)
    profile["female"]["symptom_logs"] = logs[-90:]
    saved = save_profile(profile)
    return _profile_response(saved, get_state())


# ================= GEMINI AI CHATBOT =================

_client = None


def get_client():

    global _client

    if _client is None:

        key = (
            os.getenv("GEMINI_KEY")
            or os.getenv("GEMINI_API_KEY")
        )

        if not key:

            raise RuntimeError(
                "Gemini API key is missing. Check your .env file."
            )

        _client = genai.Client(api_key=key)

    return _client


SYSTEM = """
You are BodyTwin, an AI health explainer for SYNERA,
a Human Digital Twin and Health Monitoring System.

Your responsibilities:

1. Explain health readings in simple language.
2. Explain possible lifestyle factors affecting readings.
3. Connect lifestyle factors to relevant body systems.
4. Provide three practical and safe recommendations.
5. Use the supplied digital twin data when answering.
6. Never diagnose a medical condition.
7. Never present simulated readings as real medical measurements.
8. Never invent missing sensor readings.
9. Explain abnormal readings clearly.

IMPORTANT SAFETY RULE:

If the user reports chest pain, severe breathlessness,
fainting or other serious emergency symptoms,
advise them to seek emergency medical care immediately.

Do not delay emergency care by suggesting home remedies.

Be friendly, concise and easy to understand.
"""


@app.post("/chat")
def chat(body: ChatRequest):

    try:

        current_state = get_state()
        twin = compute_twin(current_state)
        profile = load_profile()
        personalized = build_personalized_dashboard(profile, current_state)

        prompt = f"""
{SYSTEM}

Important Rules:
- Never diagnose diseases or claim medical certainty.
- Clearly distinguish estimated menstrual cycle dates from actual logged dates.
- Never tell users they are healthy or unhealthy based on incomplete data.

Selected body part:
{body.part or "General health"}

User Gender Mode:
{personalized.get("gender") or "Not specified"}

Personalized Health Summary:
{personalized}

Digital Twin Data:
{twin}

Today's Health and Lifestyle Logs:
{current_state}

User Question:
{body.message}
"""

        response = get_client().models.generate_content(
            model=MODEL,
            contents=prompt
        )

        reply = response.text

        if not reply:

            reply = (
                "Sorry, I couldn't generate a response. "
                "Please try again."
            )

        return {
            "success": True,
            "reply": reply
        }

    except Exception:

        logger.exception("Gemini chatbot error")

        return {
            "success": False,
            "reply": (
                "The AI assistant is temporarily unavailable. "
                "Please try again."
            )
        }


# ================= DOCTOR FINDER =================

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "SYNERA-BodyTwin/1.0 (health-monitoring-prototype)"

SPECIALTY_KEYWORDS = {
    "cardiologist": ["cardiology", "heart", "hospital", "clinic"],
    "pulmonologist": ["pulmonology", "chest", "respiratory", "hospital", "clinic"],
    "neurologist": ["neurology", "brain", "hospital", "clinic"],
    "orthopedic": ["orthopedic", "orthopaedic", "spine", "hospital", "clinic"],
    "physiotherapist": ["physiotherapy", "rehabilitation", "clinic", "hospital"],
    "gastroenterologist": ["gastroenterology", "digestive", "hospital", "clinic"],
    "general": ["clinic", "hospital", "doctors"]
}


def _haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def _search_nominatim(query, lat, lon, delta_deg, limit=8):
    viewbox = f"{lon - delta_deg},{lat + delta_deg},{lon + delta_deg},{lat - delta_deg}"
    response = requests.get(
        NOMINATIM_URL,
        params={
            "q": query,
            "format": "jsonv2",
            "limit": limit,
            "viewbox": viewbox,
            "bounded": 1,
            "addressdetails": 1,
            "extratags": 1
        },
        headers={"User-Agent": USER_AGENT},
        timeout=8
    )
    response.raise_for_status()
    return response.json()


def nearby(lat, lon, specialty, radius=5000):

    if not re.fullmatch(
        r"[a-zA-Z0-9 _-]{1,50}",
        specialty
    ):
        raise ValueError("Invalid medical specialty")

    spec_key = specialty.strip().lower()
    queries = list(dict.fromkeys(
        [spec_key] + SPECIALTY_KEYWORDS.get(spec_key, ["hospital", "clinic", "doctors"])
    ))

    doctors_list = []
    seen = set()
    generic_names = {"hospital", "clinic", "doctor", "doctors", "pharmacy"}

    # Try ~6km radius first, then expand to ~15km if few named results found
    for delta_deg in (max(0.055, radius / 111000.0), 0.14):
        for q in queries:
            try:
                results = _search_nominatim(q, lat, lon, delta_deg, limit=8)
            except requests.RequestException as err:
                logger.warning("Nominatim lookup failed for '%s': %s", q, err)
                continue

            for item in results:
                try:
                    item_lat = float(item["lat"])
                    item_lon = float(item["lon"])
                except (KeyError, TypeError, ValueError):
                    continue

                raw_name = (item.get("name") or "").strip()
                display = (item.get("display_name") or "").strip()
                name = raw_name or (display.split(",")[0].strip() if display else "")
                if not name:
                    continue

                item_category = (item.get("category") or "").lower()
                item_type = (item.get("type") or item_category or "healthcare").lower()
                lower_name = name.lower()
                allowed_types = {
                    "hospital", "clinic", "doctors", "doctor",
                    "healthcare", "nursing_home", "dentist", "rehabilitation"
                }
                medical_keywords = (
                    "hospital", "clinic", "medical", "health", "nursing",
                    "doctor", "care", "cardio", "neuro", "ortho", "physio",
                    "gastro", "pulmon", "respiratory", "tuberculosis", "institute"
                )
                if item_type not in allowed_types and not (
                    item_category == "healthcare"
                    or (item_category == "amenity" and any(k in lower_name for k in medical_keywords))
                ):
                    continue
                if any(bad in item_type for bad in ("college", "school", "university", "veterinary")):
                    continue
                if (
                    "veterinary" in lower_name
                    or "animal" in lower_name
                    or "pet clinic" in lower_name
                    or "institute of technology" in lower_name
                ):
                    continue

                if lower_name in generic_names and display:
                    parts = [p.strip() for p in display.split(",") if p.strip()]
                    if len(parts) > 1:
                        name = f"{name} ({parts[1]})"

                dedupe_key = (name.lower(), round(item_lat, 4), round(item_lon, 4))
                if dedupe_key in seen:
                    continue
                seen.add(dedupe_key)

                extratags = item.get("extratags") or {}
                address = item.get("address") or {}
                area = (
                    address.get("suburb")
                    or address.get("neighbourhood")
                    or address.get("city_district")
                    or address.get("city")
                    or ""
                )

                doctors_list.append({
                    "name": name,
                    "lat": item_lat,
                    "lon": item_lon,
                    "distance_km": _haversine_km(lat, lon, item_lat, item_lon),
                    "area": area,
                    "type": item_type,
                    "specialty": extratags.get("healthcare:speciality") or specialty.title()
                })

            if len(doctors_list) >= 8:
                break

        if len(doctors_list) >= 5:
            break

    doctors_list.sort(key=lambda d: d["distance_km"])
    return doctors_list[:8]


def _geocode_city(city: str):
    response = requests.get(
        NOMINATIM_URL,
        params={"q": city, "format": "jsonv2", "limit": 1},
        headers={"User-Agent": USER_AGENT},
        timeout=8
    )
    response.raise_for_status()
    items = response.json()
    if not items:
        return None
    return float(items[0]["lat"]), float(items[0]["lon"])


@app.get("/doctors")
def doctors(

    lat: float | None = Query(
        default=None,
        ge=-90,
        le=90
    ),

    lon: float | None = Query(
        default=None,
        ge=-180,
        le=180
    ),

    city: str | None = Query(
        default=None,
        min_length=1,
        max_length=100
    ),

    specialty: str = Query(
        default="general",
        min_length=1,
        max_length=50
    )
):

    try:
        if (lat is None or lon is None):
            if not city:
                raise ValueError("Location coordinates or city name required")
            coords = _geocode_city(city)
            if not coords:
                return []
            lat, lon = coords

        return nearby(
            lat,
            lon,
            specialty
        )

    except requests.RequestException:

        logger.exception(
            "OpenStreetMap request failed"
        )

        raise HTTPException(
            status_code=503,
            detail=(
                "Doctor search service is temporarily unavailable"
            )
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:

        logger.exception(
            "Doctor finder failed"
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "Unable to search for nearby healthcare facilities"
            )
        )


# ================= APPLICATION STATUS =================

@app.get("/health")
def health_check():

    return {
        "status": "healthy",
        "backend": "running",
        "ai": "configured" if (
            os.getenv("GEMINI_KEY")
            or os.getenv("GEMINI_API_KEY")
        ) else "api key missing"
    }
