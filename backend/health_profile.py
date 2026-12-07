import base64
import hashlib
import hmac
import json
import os
import secrets
from datetime import date, datetime, timedelta
from pathlib import Path
from threading import Lock


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
KEY_FILE = DATA_DIR / ".profile.key"
STORE_FILE = DATA_DIR / "profile.enc"

_store_lock = Lock()

DEFAULT_PROFILE = {
    "gender": None,  # "male" | "female" | "prefer_not_to_say" | None
    "display_name": "",
    "age": None,
    "onboarded": False,
    "female": {
        "lmp_date": None,
        "cycle_length": 28,
        "period_duration": 5,
        "show_fertile_window": True,
        "reminder_days_before": 3,
        "logged_periods": [],  # [{id, start_date, duration, flow, note}]
        "symptom_logs": []     # [{id, date, symptoms, flow, note}]
    },
    "male": {
        "height_cm": None,
        "weight_kg": None,
        "systolic_bp": None,
        "diastolic_bp": None,
        "activity_goal_steps": 8000,
        "sleep_goal_hrs": 7.5,
        "weight_history": [],  # [{date, weight_kg}]
        "bp_history": []       # [{date, systolic, diastolic}]
    },
    "general": {
        "height_cm": None,
        "weight_kg": None,
        "systolic_bp": None,
        "diastolic_bp": None
    }
}


# ================= ENCRYPTED LOCAL STORAGE =================

def _get_or_create_key() -> bytes:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if KEY_FILE.exists():
        raw = KEY_FILE.read_bytes()
        if len(raw) >= 32:
            return raw[:32]
    key = secrets.token_bytes(32)
    KEY_FILE.write_bytes(key)
    try:
        os.chmod(KEY_FILE, 0o600)
    except OSError:
        pass
    return key


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    blocks = []
    counter = 0
    while sum(len(b) for b in blocks) < length:
        block = hashlib.sha256(key + nonce + counter.to_bytes(4, "big")).digest()
        blocks.append(block)
        counter += 1
    return b"".join(blocks)[:length]


def _encrypt_bytes(plaintext: bytes, key: bytes) -> str:
    nonce = secrets.token_bytes(16)
    stream = _keystream(key, nonce, len(plaintext))
    ciphertext = bytes(a ^ b for a, b in zip(plaintext, stream))
    tag = hmac.new(key, nonce + ciphertext, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + tag + ciphertext).decode("ascii")


def _decrypt_bytes(token: str, key: bytes) -> bytes:
    raw = base64.urlsafe_b64decode(token.encode("ascii"))
    if len(raw) < 48:
        raise ValueError("Corrupted encrypted payload")
    nonce = raw[:16]
    tag = raw[16:48]
    ciphertext = raw[48:]
    expected_tag = hmac.new(key, nonce + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Invalid integrity tag")
    stream = _keystream(key, nonce, len(ciphertext))
    return bytes(a ^ b for a, b in zip(ciphertext, stream))


def _deep_merge(base: dict, incoming: dict) -> dict:
    merged = json.loads(json.dumps(base))
    for k, v in incoming.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = _deep_merge(merged[k], v)
        else:
            merged[k] = v
    return merged


def load_profile() -> dict:
    with _store_lock:
        if not STORE_FILE.exists():
            return json.loads(json.dumps(DEFAULT_PROFILE))
        try:
            key = _get_or_create_key()
            token = STORE_FILE.read_text(encoding="utf-8").strip()
            data = json.loads(_decrypt_bytes(token, key).decode("utf-8"))
            return _deep_merge(DEFAULT_PROFILE, data)
        except Exception:
            return json.loads(json.dumps(DEFAULT_PROFILE))


def save_profile(profile: dict) -> dict:
    with _store_lock:
        key = _get_or_create_key()
        payload = json.dumps(_deep_merge(DEFAULT_PROFILE, profile), ensure_ascii=False).encode("utf-8")
        STORE_FILE.write_text(_encrypt_bytes(payload, key), encoding="utf-8")
        try:
            os.chmod(STORE_FILE, 0o600)
        except OSError:
            pass
        return _deep_merge(DEFAULT_PROFILE, profile)


def reset_profile() -> dict:
    with _store_lock:
        if STORE_FILE.exists():
            STORE_FILE.unlink()
        return json.loads(json.dumps(DEFAULT_PROFILE))


# ================= DATE HELPERS =================

def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


# ================= FEMALE MENSTRUAL ANALYSIS =================

def analyze_female_health(female: dict, today: date | None = None) -> dict:
    today = today or date.today()

    cycle_length = int(female.get("cycle_length") or 28)
    period_duration = int(female.get("period_duration") or 5)
    show_fertile = bool(female.get("show_fertile_window", True))
    reminder_days = int(female.get("reminder_days_before") if female.get("reminder_days_before") is not None else 3)

    logged_periods = sorted(
        [p for p in (female.get("logged_periods") or []) if _parse_date(p.get("start_date"))],
        key=lambda p: p["start_date"]
    )
    symptom_logs = sorted(
        [s for s in (female.get("symptom_logs") or []) if _parse_date(s.get("date"))],
        key=lambda s: s["date"],
        reverse=True
    )

    lmp_dt = _parse_date(female.get("lmp_date"))
    if logged_periods:
        latest_logged_dt = _parse_date(logged_periods[-1]["start_date"])
        if latest_logged_dt and (not lmp_dt or latest_logged_dt > lmp_dt):
            lmp_dt = latest_logged_dt

    # Calculate observed cycle lengths from actual logged periods
    cycle_history = []
    for idx in range(1, len(logged_periods)):
        prev_dt = _parse_date(logged_periods[idx - 1]["start_date"])
        curr_dt = _parse_date(logged_periods[idx]["start_date"])
        if prev_dt and curr_dt:
            diff = (curr_dt - prev_dt).days
            if 15 <= diff <= 90:
                cycle_history.append({
                    "start_date": logged_periods[idx]["start_date"],
                    "length_days": diff,
                    "duration_days": int(logged_periods[idx].get("duration") or period_duration),
                    "flow": logged_periods[idx].get("flow") or "moderate"
                })

    observed_avg = None
    variation_days = None
    if cycle_history:
        lengths = [c["length_days"] for c in cycle_history]
        observed_avg = round(sum(lengths) / len(lengths), 1)
        variation_days = max(lengths) - min(lengths)

    effective_cycle = round(observed_avg) if observed_avg else cycle_length

    # Estimate upcoming cycles (next 3 cycles, explicitly marked estimated)
    estimated_next_start = None
    estimated_next_end = None
    days_until_next = None
    estimated_cycles = []
    fertile_window = None

    if lmp_dt:
        next_start = lmp_dt + timedelta(days=effective_cycle)
        while (next_start + timedelta(days=period_duration - 1)) < today - timedelta(days=21):
            next_start += timedelta(days=effective_cycle)

        estimated_next_start = next_start.isoformat()
        estimated_next_end = (next_start + timedelta(days=period_duration - 1)).isoformat()
        days_until_next = (next_start - today).days

        for i in range(3):
            c_start = next_start + timedelta(days=i * effective_cycle)
            c_end = c_start + timedelta(days=period_duration - 1)
            ovul = c_start - timedelta(days=14)
            f_start = ovul - timedelta(days=5)
            f_end = ovul + timedelta(days=1)
            estimated_cycles.append({
                "start_date": c_start.isoformat(),
                "end_date": c_end.isoformat(),
                "is_estimated": True,
                "ovulation_date": ovul.isoformat() if show_fertile else None,
                "fertile_start": f_start.isoformat() if show_fertile else None,
                "fertile_end": f_end.isoformat() if show_fertile else None
            })

        if show_fertile and estimated_cycles:
            fertile_window = {
                "ovulation_date": estimated_cycles[0]["ovulation_date"],
                "start_date": estimated_cycles[0]["fertile_start"],
                "end_date": estimated_cycles[0]["fertile_end"],
                "is_estimated": True
            }

    # Regularity assessment (never claim healthy/unhealthy on incomplete info)
    if not lmp_dt:
        regularity_status = "Incomplete data"
        regularity_detail = (
            "Enter your last menstrual period (LMP) date and cycle preferences to generate "
            "personalized cycle estimates."
        )
    elif len(cycle_history) < 2:
        regularity_status = "Building baseline"
        regularity_detail = (
            "At least 2-3 logged cycles are needed to evaluate cycle regularity. "
            "Current dates are estimates based on your configured average cycle length."
        )
    else:
        out_of_range = any(c["length_days"] < 21 or c["length_days"] > 35 for c in cycle_history)
        if variation_days is not None and variation_days <= 7 and not out_of_range:
            regularity_status = "Consistent pattern"
            regularity_detail = (
                f"Your {len(cycle_history)} logged cycles average {observed_avg} days "
                f"with a variation of {variation_days} days, which falls within typical variation."
            )
        else:
            regularity_status = "Noticeable variation"
            regularity_detail = (
                f"Logged cycles show a variation of {variation_days} days (average {observed_avg} days). "
                "Consider sharing your cycle history with a gynecologist if irregular cycles persist."
            )

    # Reminders
    reminders = []
    if estimated_next_start and days_until_next is not None:
        if 0 <= days_until_next <= reminder_days:
            when = "today" if days_until_next == 0 else f"in {days_until_next} day(s)"
            reminders.append({
                "type": "reminder",
                "title": "Upcoming Estimated Period",
                "message": (
                    f"Your estimated next period begins {when} ({estimated_next_start}). "
                    "Estimates are based on your logged cycle data and may vary."
                )
            })
        elif days_until_next < 0:
            overdue = abs(days_until_next)
            reminders.append({
                "type": "info",
                "title": "Estimated Period Date Passed",
                "message": (
                    f"Your estimated date ({estimated_next_start}) passed {overdue} day(s) ago. "
                    "Log your actual start date if it began, or continue tracking changes."
                )
            })

    # Symptom & warning sign analysis
    recent_cutoff = (today - timedelta(days=35)).isoformat()
    recent_symptoms = [s for s in symptom_logs if s["date"] >= recent_cutoff]

    symptom_counts = {}
    has_emergency = False
    has_heavy_or_severe = False
    has_irregular_bleeding = False

    for entry in recent_symptoms:
        flow = (entry.get("flow") or "").lower()
        if flow == "unusually_heavy":
            has_heavy_or_severe = True
        for sym in entry.get("symptoms") or []:
            symptom_counts[sym] = symptom_counts.get(sym, 0) + 1
            if sym == "fainting":
                has_emergency = True
            elif sym in ("severe_pain", "heavy_bleeding"):
                has_heavy_or_severe = True
            elif sym == "irregular_bleeding":
                has_irregular_bleeding = True

    for p in logged_periods:
        if p["start_date"] >= recent_cutoff and (p.get("flow") or "").lower() == "unusually_heavy":
            has_heavy_or_severe = True

    alerts = []
    insights = []

    if has_emergency:
        alerts.append({
            "type": "critical",
            "sensor": "Emergency Symptom Reported",
            "value": "Fainting / Dizziness",
            "message": (
                "Fainting or severe dizziness—especially alongside bleeding or severe pain—requires "
                "immediate emergency medical care. Please seek urgent help right away."
            )
        })
        insights.append(
            "Emergency warning: Fainting was logged. Seek immediate emergency medical evaluation rather than waiting."
        )

    if has_heavy_or_severe or has_irregular_bleeding:
        flags = []
        if has_heavy_or_severe:
            flags.append("unusually heavy bleeding or severe pain")
        if has_irregular_bleeding:
            flags.append("irregular bleeding")
        flag_text = " and ".join(flags)
        alerts.append({
            "type": "warning",
            "sensor": "Gynecological Review Advised",
            "value": flag_text.title(),
            "message": (
                f"You reported {flag_text}. A gynecologist or healthcare clinician can help "
                "evaluate these symptoms safely."
            )
        })
        insights.append(
            f"Medical review recommended: Because you logged {flag_text}, consider scheduling an evaluation with a gynecologist."
        )

    if regularity_status == "Noticeable variation":
        insights.append(
            "Persistent cycle shifts or variations greater than 7-9 days are worth discussing with a gynecologist."
        )

    if estimated_next_start:
        insights.append(
            f"Estimated next period: {estimated_next_start} to {estimated_next_end} "
            f"(estimated using a {effective_cycle}-day cycle)."
        )
    else:
        insights.append(
            "Add your last menstrual period (LMP) date to see estimated cycle dates and personalized reminders."
        )

    if symptom_counts:
        top_sym = ", ".join(
            f"{k.replace('_', ' ')} ({v}x)"
            for k, v in sorted(symptom_counts.items(), key=lambda item: -item[1])[:4]
        )
        insights.append(f"Recent logged symptoms (past 35 days): {top_sym}.")

    insights.append(
        "Note: Predictions and insights are informational estimates—not medical diagnoses."
    )

    return {
        "effective_lmp": lmp_dt.isoformat() if lmp_dt else None,
        "effective_cycle_length": effective_cycle,
        "period_duration": period_duration,
        "estimated_next_start": estimated_next_start,
        "estimated_next_end": estimated_next_end,
        "days_until_next": days_until_next,
        "fertile_window": fertile_window,
        "estimated_cycles": estimated_cycles,
        "logged_periods": logged_periods,
        "cycle_history": cycle_history,
        "observed_average_cycle": observed_avg,
        "cycle_variation_days": variation_days,
        "regularity_status": regularity_status,
        "regularity_detail": regularity_detail,
        "symptom_counts": symptom_counts,
        "recent_symptoms": recent_symptoms[:15],
        "reminders": reminders,
        "alerts": alerts,
        "insights": insights
    }


# ================= MALE / GENERAL HEALTH ANALYSIS =================

def analyze_male_or_general_health(profile: dict, state: dict, mode: str) -> dict:
    section = profile.get("male") if mode == "male" else profile.get("general")
    section = section or {}

    height_cm = section.get("height_cm")
    weight_kg = section.get("weight_kg")
    sys_bp = section.get("systolic_bp")
    dia_bp = section.get("diastolic_bp")

    hr = state.get("hr")
    sleep = state.get("sleep")
    steps = state.get("steps")
    water = state.get("water")
    workout = state.get("workout")

    bmi = None
    bmi_context = "Incomplete data — enter height and weight to calculate BMI."
    if height_cm and weight_kg and height_cm > 0:
        bmi = round(weight_kg / ((height_cm / 100) ** 2), 1)
        if bmi < 18.5:
            bmi_context = "Below typical adult BMI reference range (18.5-24.9)."
        elif bmi < 25.0:
            bmi_context = "Within typical adult BMI reference range (18.5-24.9). BMI is only one general indicator."
        elif bmi < 30.0:
            bmi_context = "Above typical BMI reference range (25.0-29.9); consider discussing body composition with a clinician."
        else:
            bmi_context = "Significantly above typical BMI reference range (30+); personalized medical guidance may help."

    bp_status = "No blood pressure reading logged"
    alerts = []
    insights = []

    if sys_bp is not None and dia_bp is not None:
        if sys_bp >= 180 or dia_bp >= 120:
            bp_status = "Critically elevated reading"
            alerts.append({
                "type": "critical",
                "sensor": "Blood Pressure",
                "value": f"{sys_bp}/{dia_bp} mmHg",
                "message": (
                    "Severely elevated blood pressure logged. If accompanied by chest pain, shortness of breath, "
                    "vision changes, or weakness, seek emergency medical care immediately."
                )
            })
        elif sys_bp >= 140 or dia_bp >= 90:
            bp_status = "Elevated reading"
            alerts.append({
                "type": "warning",
                "sensor": "Blood Pressure",
                "value": f"{sys_bp}/{dia_bp} mmHg",
                "message": (
                    "Blood pressure reading is above typical resting levels. Rest for 5 minutes, recheck, "
                    "and consult a physician if elevated readings continue."
                )
            })
        elif sys_bp < 90 or dia_bp < 60:
            bp_status = "Lower reading"
            insights.append(
                f"Logged blood pressure ({sys_bp}/{dia_bp} mmHg) is lower than average; seek prompt care if you feel dizzy or faint."
            )
        else:
            bp_status = "Within typical resting reference range"
            insights.append(f"Logged blood pressure ({sys_bp}/{dia_bp} mmHg) is within typical resting reference bounds.")
    else:
        insights.append("Blood pressure has not been entered yet—log systolic/diastolic values when measured with a cuff.")

    # Activity & sleep reminders
    reminders = []
    step_goal = int(section.get("activity_goal_steps") or 8000)
    sleep_goal = float(section.get("sleep_goal_hrs") or 7.5)

    if steps is not None and steps < step_goal:
        remaining = step_goal - int(steps)
        reminders.append({
            "type": "reminder",
            "title": "Daily Activity Reminder",
            "message": f"{remaining} steps remaining toward your {step_goal}-step daily target."
        })

    if sleep is not None and sleep < sleep_goal:
        insights.append(
            f"Logged sleep ({sleep:g} hrs) is below your {sleep_goal:g}-hour goal, which may affect cardiovascular recovery and energy."
        )

    if water is not None and water < 2.0:
        reminders.append({
            "type": "reminder",
            "title": "Hydration Check",
            "message": f"Water intake is {water:g} L today. Aim for steady hydration throughout the day."
        })

    if hr is not None:
        insights.append(f"Current heart rate reading is {hr} BPM (simulated/connected sensor).")

    if bmi is not None:
        insights.append(f"Estimated BMI is {bmi} ({bmi_context})")
    else:
        insights.append("Enter height and weight to track BMI alongside your activity and cardiovascular data.")

    if mode == "male":
        reminders.append({
            "type": "info",
            "title": "Preventive Cardiovascular Check",
            "message": "Periodic resting blood pressure and lipid screenings with a primary care doctor help track long-term heart trends."
        })

    insights.append("Note: Indicators are informational only and never replace medical evaluation.")

    return {
        "bmi": bmi,
        "bmi_context": bmi_context,
        "bp_status": bp_status,
        "systolic_bp": sys_bp,
        "diastolic_bp": dia_bp,
        "height_cm": height_cm,
        "weight_kg": weight_kg,
        "activity_goal_steps": step_goal,
        "sleep_goal_hrs": sleep_goal,
        "weight_history": section.get("weight_history") or [],
        "bp_history": section.get("bp_history") or [],
        "reminders": reminders,
        "alerts": alerts,
        "insights": insights
    }


def build_personalized_dashboard(profile: dict, state: dict) -> dict:
    gender = profile.get("gender")
    if gender == "female":
        female_data = analyze_female_health(profile.get("female") or {})
        return {
            "gender": gender,
            "onboarded": bool(profile.get("onboarded")),
            "display_name": profile.get("display_name") or "",
            "age": profile.get("age"),
            "female": female_data,
            "male": None,
            "general": None,
            "alerts": female_data["alerts"],
            "reminders": female_data["reminders"],
            "insights": female_data["insights"]
        }

    mode = "male" if gender == "male" else "general"
    metrics = analyze_male_or_general_health(profile, state, mode)
    return {
        "gender": gender or "prefer_not_to_say",
        "onboarded": bool(profile.get("onboarded")),
        "display_name": profile.get("display_name") or "",
        "age": profile.get("age"),
        "female": None,
        "male": metrics if mode == "male" else None,
        "general": metrics if mode == "general" else None,
        "alerts": metrics["alerts"],
        "reminders": metrics["reminders"],
        "insights": metrics["insights"]
    }
