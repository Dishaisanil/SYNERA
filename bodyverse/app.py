
import os
import sqlite3
from datetime import datetime

from flask import Flask, render_template, request, jsonify
from flask_cors import CORS

from face_health_analyzer import analyze_face_and_body


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
CORS(app)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(BASE_DIR, "bodyverse.db")


hardware_state = {
    "connected": False,
    "last_seen": None,
    "ir_activity_count": 0,
    "ir_status": "Idle (No hardware ping yet)"
}


def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            sleep_hours REAL,
            water_liters REAL,
            steps INTEGER,
            stress_level TEXT,
            nutrition_quality TEXT,
            health_score INTEGER
        )
    """)

    conn.commit()
    conn.close()


init_db()


def evaluate_twin(sleep, water, steps, stress, nutrition):
    score = 100

    systems = {
        "nervous": {
            "status": "Optimal",
            "level": "green",
            "note": "Balanced cognitive focus and autonomic regulation."
        },
        "cardiovascular": {
            "status": "Optimal",
            "level": "green",
            "note": "Steady circulatory workload and recovery capacity."
        },
        "respiratory": {
            "status": "Optimal",
            "level": "green",
            "note": "Normal oxygen demand and breathing efficiency."
        },
        "muscular": {
            "status": "Optimal",
            "level": "green",
            "note": "Adequate recovery and movement stimulus."
        },
        "skeletal": {
            "status": "Optimal",
            "level": "green",
            "note": "Healthy load-bearing movement and posture support."
        },
        "digestive": {
            "status": "Optimal",
            "level": "green",
            "note": "Supported metabolic processing and hydration."
        }
    }

    insights = []

    if sleep < 6:
        score -= 22
        systems["nervous"] = {
            "status": "Strained",
            "level": "red",
            "note": "Sleep deficit may affect focus and recovery."
        }
        systems["muscular"] = {
            "status": "Fatigued",
            "level": "yellow",
            "note": "Reduced sleep may affect muscle recovery."
        }
        insights.append(
            f"Sleep ({sleep}h): Short sleep may affect nervous system "
            "recovery and muscular repair."
        )

    elif sleep < 7:
        score -= 10
        systems["nervous"] = {
            "status": "Moderate Load",
            "level": "yellow",
            "note": "Mild cognitive fatigue is possible."
        }

    if water < 1.5:
        score -= 18
        systems["cardiovascular"] = {
            "status": "Elevated Strain",
            "level": "yellow",
            "note": "Lower fluid intake may affect circulation."
        }
        systems["digestive"] = {
            "status": "Sluggish",
            "level": "yellow",
            "note": "Low fluid intake may affect digestion."
        }
        insights.append(
            f"Hydration ({water}L): Consider maintaining adequate "
            "fluid intake."
        )

    if steps < 4000:
        score -= 18
        systems["skeletal"] = {
            "status": "Under-stimulated",
            "level": "yellow",
            "note": "Low movement may reduce bone-loading activity."
        }
        systems["respiratory"] = {
            "status": "Low Conditioning",
            "level": "yellow",
            "note": "Physical activity supports respiratory fitness."
        }
        insights.append(
            f"Activity ({steps} steps): Regular movement supports "
            "overall physical activity."
        )

    elif steps >= 8000:
        systems["respiratory"] = {
            "status": "Active",
            "level": "green",
            "note": "Regular movement supports aerobic fitness."
        }
        systems["skeletal"] = {
            "status": "Strong",
            "level": "green",
            "note": "Regular movement supports bone health."
        }

    if stress == "High":
        score -= 20
        systems["nervous"] = {
            "status": "Overdrive",
            "level": "red",
            "note": "High stress may increase nervous system activity."
        }
        systems["cardiovascular"] = {
            "status": "Elevated Load",
            "level": "red",
            "note": "Stress can affect cardiovascular activity."
        }
        systems["digestive"] = {
            "status": "Suppressed",
            "level": "yellow",
            "note": "Stress may influence digestive activity."
        }
        insights.append(
            "Stress (High): Recovery breaks and relaxation "
            "can support wellbeing."
        )

    elif stress in ("Moderate", "Medium"):
        score -= 8

        if systems["nervous"]["level"] == "green":
            systems["nervous"] = {
                "status": "Moderate Load",
                "level": "yellow",
                "note": "Moderate daily stress may affect recovery."
            }

        insights.append(
            "Stress (Medium): Brief recovery breaks may help."
        )

    if nutrition == "Poor":
        score -= 15
        systems["digestive"] = {
            "status": "Stressed",
            "level": "red",
            "note": "Nutrition quality can influence digestive wellbeing."
        }
        insights.append(
            "Nutrition (Poor): A balanced diet supports energy "
            "and general wellbeing."
        )

    elif nutrition == "Average":
        score -= 5

        if systems["digestive"]["level"] == "green":
            systems["digestive"] = {
                "status": "Moderate",
                "level": "yellow",
                "note": "A varied diet with fiber supports digestion."
            }

    if not insights:
        insights.append(
            "Your lifestyle inputs are within the balanced "
            "parameters used by this demonstration."
        )

    return {
        "score": max(10, min(100, score)),
        "systems": systems,
        "insights": insights
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/analyze", methods=["POST"])
def analyze():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "ok": False,
            "error": "Invalid JSON payload."
        }), 400

    try:
        sleep = float(data.get("sleep", 7))
        water = float(data.get("water", 2.0))
        steps = int(float(data.get("steps", 6000)))
        stress = str(data.get("stress", "Low"))
        nutrition = str(data.get("nutrition", "Balanced"))

    except (TypeError, ValueError):
        return jsonify({
            "ok": False,
            "error": "Invalid lifestyle parameter values."
        }), 400

    result = evaluate_twin(
        sleep, water, steps, stress, nutrition
    )

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    c.execute(
        """
        INSERT INTO logs (
            timestamp,
            sleep_hours,
            water_liters,
            steps,
            stress_level,
            nutrition_quality,
            health_score
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            sleep,
            water,
            steps,
            stress,
            nutrition,
            result["score"]
        )
    )

    conn.commit()
    conn.close()

    return jsonify(result)


@app.route("/api/simulate", methods=["POST"])
def simulate():
    data = request.get_json(silent=True)

    if (
        not isinstance(data, dict)
        or not isinstance(data.get("current"), dict)
        or not isinstance(data.get("simulated"), dict)
    ):
        return jsonify({
            "ok": False,
            "error": "Both current and simulated objects are required."
        }), 400

    try:
        cur_in = data["current"]
        sim_in = data["simulated"]

        current = evaluate_twin(
            float(cur_in["sleep"]),
            float(cur_in["water"]),
            int(float(cur_in["steps"])),
            str(cur_in["stress"]),
            str(cur_in["nutrition"])
        )

        simulated = evaluate_twin(
            float(sim_in["sleep"]),
            float(sim_in["water"]),
            int(float(sim_in["steps"])),
            str(sim_in["stress"]),
            str(sim_in["nutrition"])
        )

    except (KeyError, TypeError, ValueError):
        return jsonify({
            "ok": False,
            "error": "Invalid simulation input fields."
        }), 400

    return jsonify({
        "current": current,
        "simulated": simulated,
        "delta": simulated["score"] - current["score"]
    })


@app.route("/api/hardware", methods=["GET", "POST"])
def hardware():
    if request.method == "POST":
        payload = request.get_json(silent=True) or {}

        if not isinstance(payload, dict):
            return jsonify({
                "ok": False,
                "error": "Invalid JSON payload."
            }), 400

        hardware_state["connected"] = True
        hardware_state["last_seen"] = datetime.now().strftime("%H:%M:%S")

        try:
            count_val = (
                int(payload["count"])
                if "count" in payload
                else hardware_state["ir_activity_count"] + 1
            )
        except (TypeError, ValueError):
            count_val = hardware_state["ir_activity_count"] + 1

        hardware_state["ir_activity_count"] = max(0, count_val)

        hardware_state["ir_status"] = str(
            payload.get(
                "status",
                "Movement / Repetition Detected"
            )
        )

        return jsonify({
            "ok": True,
            "state": hardware_state
        })

    return jsonify(hardware_state)


# BODYVERSE AI FACE ANALYSIS ROUTE
@app.route("/api/vision-scan", methods=["POST"])
def vision_scan():
    try:
        payload = request.get_json(silent=True)

        if not isinstance(payload, dict):
            return jsonify({
                "ok": False,
                "error": "Invalid JSON request body."
            }), 400

        image_data = payload.get("image")

        if not image_data:
            return jsonify({
                "ok": False,
                "error": "No image provided."
            }), 400

        result = analyze_face_and_body(image_data)

        status_code = 200 if result.get("ok") else 400

        return jsonify(result), status_code

    except Exception:
        app.logger.exception("Face analysis failed")

        return jsonify({
            "ok": False,
            "error": "Unexpected server error while processing image."
        }), 500


@app.errorhandler(413)
def payload_too_large(_err):
    return jsonify({
        "ok": False,
        "error": "Image payload is too large. Maximum image size is 8 MB."
    }), 413


if __name__ == "__main__":
    init_db()
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )
