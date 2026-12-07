
import math


def compute_twin(d):
    """
    Calculate estimated wellness scores for six body systems.

    Scores are illustrative lifestyle indicators, not medical diagnoses.
    Sensor alerts are generated separately from wellness scores.
    """

    # ---------- safe input handling ----------

    defaults = {
        "sleep": 7,
        "water": 2.5,
        "sitting": 4,
        "steps": 6000,
        "stress": 3,
        "workout": 3,
        "protein": 80,
        "hr": 72,
        "spo2": 98
    }

    def get_value(key):
        try:
            value = float(d.get(key, defaults[key]))

            if not math.isfinite(value):
                return defaults[key]

            return value

        except (TypeError, ValueError):
            return defaults[key]

    sleep = get_value("sleep")
    water = get_value("water")
    sitting = get_value("sitting")
    steps = get_value("steps")
    stress = get_value("stress")
    workout = get_value("workout")
    protein = get_value("protein")
    hr = get_value("hr")
    spo2 = get_value("spo2")

    # ---------- initialize body systems ----------

    systems = {
        name: {
            "score": 100,
            "causes": []
        }
        for name in [
            "heart",
            "lungs",
            "brain",
            "spine",
            "muscles",
            "gut"
        ]
    }

    # ---------- scoring function ----------

    def hit(system, points, reason):
        systems[system]["score"] = max(
            0,
            systems[system]["score"] - points
        )
        systems[system]["causes"].append(reason)

    # ---------- sleep analysis ----------

    if sleep < 6:
        hit(
            "brain",
            25,
            f"Only {sleep:g} hours of sleep may affect memory and concentration."
        )

        hit(
            "muscles",
            15,
            "Insufficient sleep may reduce overnight muscle recovery."
        )

    elif sleep >= 7:
        systems["brain"]["causes"].append(
            "Sleep duration is within the commonly recommended range."
        )

    # ---------- hydration analysis ----------

    if water < 2:
        hit(
            "heart",
            10,
            "Low water intake may contribute to dehydration."
        )

        hit(
            "muscles",
            10,
            "Insufficient hydration may increase muscle cramp risk."
        )

    # ---------- sitting analysis ----------

    if sitting > 7:
        hit(
            "spine",
            30,
            f"{sitting:g} hours of sitting may increase back discomfort."
        )

        hit(
            "gut",
            10,
            "Prolonged sitting may reduce daily physical activity."
        )

    # ---------- stress analysis ----------

    if stress > 7:
        hit(
            "heart",
            20,
            "High stress may affect heart rate and blood pressure."
        )

        hit(
            "gut",
            15,
            "Stress may influence digestion through the gut-brain connection."
        )

        hit(
            "brain",
            15,
            "High stress may affect concentration and mental well-being."
        )

    # ---------- exercise and protein analysis ----------

    if workout > 6 and protein < 60:
        hit(
            "muscles",
            25,
            "High exercise activity with low protein intake may affect recovery."
        )

    # ---------- activity analysis ----------

    if steps < 3000:
        hit(
            "heart",
            10,
            "Low daily step count indicates limited physical activity."
        )

    # ---------- sensor analysis ----------

    if spo2 < 94:
        hit(
            "lungs",
            40,
            f"SpO2 reading of {spo2:g}% is below the expected range."
        )

    if hr > 100:
        hit(
            "heart",
            15,
            f"Heart rate of {hr:g} bpm is elevated for many resting adults."
        )

    # ---------- body system colors ----------

    for system in systems.values():

        score = system["score"]

        if score >= 75:
            system["color"] = "green"

        elif score >= 50:
            system["color"] = "yellow"

        else:
            system["color"] = "red"

    # ---------- health alerts ----------

    alerts = []

    if spo2 <= 90:
        alerts.append({
            "type": "critical",
            "sensor": "SpO2",
            "value": spo2,
            "message": "Very low oxygen reading detected. Seek urgent medical assessment. If you have severe breathlessness, chest pain or confusion, seek emergency care."
        })

    elif spo2 < 94:
        alerts.append({
            "type": "warning",
            "sensor": "SpO2",
            "value": spo2,
            "message": "Oxygen reading is below the expected range. Recheck the sensor and seek medical advice if it remains low."
        })

    if hr > 150:
        alerts.append({
            "type": "critical",
            "sensor": "Heart Rate",
            "value": hr,
            "message": "Very high heart rate reading detected. Rest and seek urgent medical assessment, especially if symptoms are present."
        })

    elif hr > 100:
        alerts.append({
            "type": "warning",
            "sensor": "Heart Rate",
            "value": hr,
            "message": "Heart rate is elevated for many resting adults. Rest and recheck the reading."
        })

    # ---------- hardware status & movement alerts ----------

    hw_status = (d.get("hardware_status") or "").strip()
    hw_connected = bool(d.get("hardware_connected"))
    accel_mag = d.get("accel_magnitude")

    if hw_connected and hw_status:
        lower_status = hw_status.lower()
        neutral_statuses = {
            "monitoring readings",
            "waiting for readings...",
            "waiting for sensor",
            "normal",
            "ok",
            "idle"
        }
        if lower_status not in neutral_statuses:
            is_critical = any(
                kw in lower_status
                for kw in ("fall", "critical", "emergency", "danger", "very low", "very high")
            )
            alerts.append({
                "type": "critical" if is_critical else "warning",
                "sensor": "Hardware Sensor Alert",
                "value": hw_status,
                "message": (
                    f"ESP32 hardware reported: \"{hw_status}\". "
                    + (
                        "Check the person immediately and seek emergency medical care if needed."
                        if is_critical
                        else "Please check the sensor placement and monitor readings."
                    )
                )
            })

    if hw_connected and accel_mag is not None and accel_mag > 22.0:
        alerts.append({
            "type": "critical",
            "sensor": "Sudden Movement / Impact",
            "value": f"{accel_mag:.1f} m/s²",
            "message": "High acceleration spike detected by the ESP32 motion sensor. Verify user safety immediately."
        })

    # ---------- overall wellness score ----------

    overall_score = round(
        sum(item["score"] for item in systems.values()) / len(systems)
    )

    # ---------- final digital twin response ----------

    return {
        **systems,
        "overall_score": overall_score,
        "alerts": alerts
    }
