
"""Inference engine for BODYVERSE multi-feature face health AI detection."""

from __future__ import annotations

import base64
from pathlib import Path
import re
import threading

import cv2
import joblib
import numpy as np

from face_feature_extractor import FEATURE_NAMES, extract_face_features

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "face_health_model.joblib"
FEAT_INDEX = {name: idx for idx, name in enumerate(FEATURE_NAMES)}

_MODEL_LOCK = threading.Lock()
_MODEL_BUNDLE = None


def _get_model_bundle():
    global _MODEL_BUNDLE

    if _MODEL_BUNDLE is None:
        with _MODEL_LOCK:
            if _MODEL_BUNDLE is None and MODEL_PATH.exists():
                _MODEL_BUNDLE = joblib.load(MODEL_PATH)

    return _MODEL_BUNDLE


def _predict_task(task_bundle: dict, feature_vec: np.ndarray) -> dict:
    idxs = [FEAT_INDEX[n] for n in task_bundle["features"]]
    X_in = feature_vec[idxs].reshape(1, -1)

    pipe = task_bundle["pipeline"]
    classes = task_bundle["classes"]
    probs = pipe.predict_proba(X_in)[0]

    pred_idx = int(np.argmax(probs))

    severity_pct = int(round(
        100.0 * (
            0.0 * probs[0]
            + 0.5 * probs[1]
            + 1.0 * probs[2]
        )
    ))

    return {
        "label": classes[pred_idx],
        "class_index": pred_idx,
        "confidence": int(round(float(probs[pred_idx]) * 100.0)),
        "probabilities": {
            c: round(float(p), 3)
            for c, p in zip(classes, probs)
        },
        "severity_score": severity_pct,
    }


def _draw_annotated_preview(
    img: np.ndarray,
    rois: dict,
    spots: list[tuple[int, int, int]]
) -> str | None:

    canvas = img.copy()

    if "face" in rois:
        x1, y1, x2, y2 = rois["face"]
        cv2.rectangle(
            canvas,
            (x1, y1),
            (x2, y2),
            (220, 195, 70),
            2
        )

    for key in ("left_under_eye", "right_under_eye"):
        if key in rois:
            x1, y1, x2, y2 = rois[key]
            cv2.rectangle(
                canvas,
                (x1, y1),
                (x2, y2),
                (255, 180, 90),
                1
            )

    for cx, cy, r in spots[:25]:
        rad = max(5, min(18, r + 2))
        cv2.circle(
            canvas,
            (cx, cy),
            rad,
            (80, 110, 255),
            2
        )

    ok, buf = cv2.imencode(
        ".jpg",
        canvas,
        [int(cv2.IMWRITE_JPEG_QUALITY), 84]
    )

    if not ok:
        return None

    b64 = base64.b64encode(buf.tobytes()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def _quality_labels(quality: dict) -> tuple[str, str, str]:
    b = quality["brightness"]
    c = quality["contrast"]
    s = quality["sharpness"]

    if b < 65:
        lighting = "Too Dark"
    elif b > 205:
        lighting = "Too Bright / Glare"
    elif 85 <= b <= 185:
        lighting = "Well-Lit"
    else:
        lighting = "Moderate"

    if s < 45 or c < 22:
        clarity = "Soft / Low Detail"
    elif s >= 120 and c >= 32:
        clarity = "Sharp"
    else:
        clarity = "Good"

    if lighting == "Well-Lit" and clarity in ("Sharp", "Good"):
        overall = "High Quality Scan"
    elif (
        lighting in ("Too Dark", "Too Bright / Glare")
        or clarity == "Soft / Low Detail"
    ):
        overall = "Fair (Adjust Light/Focus)"
    else:
        overall = "Good"

    return lighting, clarity, overall


def _build_skincare_routine(
    skin_type_idx: int,
    skin_type_label: str,
    pimples_idx: int,
    dark_circles_idx: int,
    fatigue_idx: int,
    redness_idx: int,
) -> dict:
    """
    Create a simple general skincare routine.

    Image predictions are experimental and are not used to prescribe
    skincare treatments or diagnose skin conditions.
    """

    morning_routine = [
        {
            "title": "Gentle cleansing",
            "description": (
                "Wash your face gently with a mild cleanser. "
                "Avoid harsh scrubbing."
            ),
            "time": "Morning",
        },
        {
            "title": "Moisturizer",
            "description": (
                "Apply a comfortable, gentle moisturizer "
                "to help keep your skin hydrated."
            ),
            "time": "Morning",
        },
        {
            "title": "Sun protection",
            "description": (
                "Use broad-spectrum SPF 30 or higher sunscreen "
                "when going outdoors."
            ),
            "time": "Morning",
        },
    ]

    daytime_care = [
        {
            "title": "Stay hydrated",
            "description": (
                "Drink water regularly throughout the day."
            ),
            "time": "Daytime",
        },
        {
            "title": "Sun protection",
            "description": (
                "Reapply sunscreen according to its label, "
                "especially after sweating or being outdoors."
            ),
            "time": "Daytime",
        },
        {
            "title": "Screen breaks",
            "description": (
                "Take regular breaks from screens and rest your eyes."
            ),
            "time": "Daytime",
        },
    ]

    evening_routine = [
        {
            "title": "Gentle cleansing",
            "description": (
                "Clean your face gently to remove everyday dirt "
                "and sunscreen."
            ),
            "time": "Evening",
        },
        {
            "title": "Moisturizer",
            "description": (
                "Apply moisturizer to keep your skin comfortable "
                "overnight."
            ),
            "time": "Evening",
        },
    ]

    notes = [
        (
            "These suggestions are general skincare guidance, "
            "not medical advice."
        ),
        (
            "Camera-based predictions can be affected by lighting, "
            "camera quality and image conditions."
        ),
        (
            "Avoid adding strong skincare treatments based only "
            "on an AI image prediction."
        ),
    ]

    return {
        "skin_profile": skin_type_label,
        "morning_routine": morning_routine,
        "daytime_care": daytime_care,
        "evening_routine": evening_routine,
        "steps": morning_routine + daytime_care + evening_routine,
        "notes": notes,
    }


def analyze_face_and_body(image_data: str) -> dict:
    """Analyze a base64/data-URL facial image."""

    try:
        if not isinstance(image_data, str) or not image_data.strip():
            return {
                "ok": False,
                "error": "Invalid image data."
            }

        cleaned = re.sub(
            r"^data:image/[^;]+;base64,",
            "",
            image_data.strip()
        )

        image_bytes = base64.b64decode(cleaned, validate=True)

        if len(image_bytes) > 5 * 1024 * 1024:
            return {
                "ok": False,
                "error": "Image is too large. Please use an image under 5 MB."
            }

        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)

        if img is None:
            return {
                "ok": False,
                "error": "The image could not be decoded."
            }

        h, w = img.shape[:2]

        if w < 100 or h < 100:
            return {
                "ok": False,
                "error": "Please choose a larger, clearer image (at least 100x100)."
            }

        feat_res = extract_face_features(img)

        if not feat_res.get("ok"):
            return {
                "ok": False,
                "error": feat_res.get(
                    "error",
                    "Feature extraction failed."
                )
            }

        quality = feat_res["quality"]

        lighting, clarity, overall_q = _quality_labels(quality)
        brightness_int = int(round(quality["brightness"]))

        if not feat_res["face_detected"]:
            return {
                "ok": True,
                "face_detected": False,
                "face_count": 0,
                "lighting": lighting,
                "clarity": clarity,
                "brightness": brightness_int,
                "overall": "No Face Detected",
                "face_health": None,
                "annotated_image": None,
                "tips": [
                    "Center your face clearly facing the camera in even light.",
                    "Remove obstructions and avoid strong backlighting.",
                ],
                "disclaimer": (
                    "AI visual screening for wellness and educational "
                    "demonstration only. Not a medical diagnosis."
                ),
            }

        bundle = _get_model_bundle()

        if bundle is None:
            return {
                "ok": False,
                "error": (
                    "Trained AI model (face_health_model.joblib) not found. "
                    "Run train_face_health_model.py first."
                ),
            }

        vec = feat_res["feature_vector"]
        fd = feat_res["feature_dict"]
        tasks = bundle["tasks"]

        pimples_res = _predict_task(tasks["pimples"], vec)
        dark_circles_res = _predict_task(tasks["dark_circles"], vec)
        fatigue_res = _predict_task(tasks["eye_fatigue"], vec)
        redness_res = _predict_task(tasks["redness"], vec)
        skin_type_res = _predict_task(tasks["skin_type"], vec)

        st_probs = skin_type_res["probabilities"]

        oil_base = (
            15.0 * st_probs.get("Dry", 0.0)
            + 50.0 * st_probs.get("Balanced / Combination", 0.0)
            + 92.0 * st_probs.get("Oily / Shiny", 0.0)
        )

        shine_boost = min(
            25.0,
            fd["tzone_shine_ratio"] * 450.0
        )

        oiliness_score = int(round(
            np.clip(
                0.75 * oil_base + 0.25 * shine_boost * 4.0,
                5,
                98
            )
        ))

        dry_base = (
            90.0 * st_probs.get("Dry", 0.0)
            + 38.0 * st_probs.get("Balanced / Combination", 0.0)
            + 12.0 * st_probs.get("Oily / Shiny", 0.0)
        )

        dryness_score = int(round(
            np.clip(dry_base, 5, 98)
        ))

        imbalance_penalty = abs(oiliness_score - 45) * 0.45

        overall_health = int(round(
            np.clip(
                100.0
                - 0.30 * pimples_res["severity_score"]
                - 0.24 * dark_circles_res["severity_score"]
                - 0.20 * fatigue_res["severity_score"]
                - 0.14 * redness_res["severity_score"]
                - 0.12 * imbalance_penalty,
                22,
                98,
            )
        ))

        if overall_health >= 80:
            health_grade = "Vibrant & Balanced"
        elif overall_health >= 62:
            health_grade = "Good (Minor Care Areas)"
        elif overall_health >= 45:
            health_grade = "Moderate Strain Detected"
        else:
            health_grade = "Needs Recovery & Care"

        tips = [
            (
                "Use a gentle cleansing routine and avoid "
                "scrubbing or picking at your skin."
            ),
            (
                "Use a comfortable moisturizer and broad-spectrum "
                "sunscreen as part of everyday skin care."
            ),
        ]

        if dark_circles_res["class_index"] >= 1:
            tips.append(
                "Maintain a regular sleep schedule and take care "
                "of your general hydration."
            )

        if fatigue_res["class_index"] >= 1:
            tips.append(
                "Take regular screen breaks and rest your eyes."
            )

        if redness_res["class_index"] >= 1:
            tips.append(
                "Choose gentle, fragrance-free skincare and avoid "
                "harsh scrubs."
            )

        if lighting != "Well-Lit":
            tips.append(
                f"Scan tip: Lighting was '{lighting}'. "
                "Even lighting can improve image consistency."
            )

        annotated_b64 = _draw_annotated_preview(
            feat_res["working_image"],
            feat_res["rois"],
            feat_res["spots"],
        )

        skincare_routine = _build_skincare_routine(
            skin_type_idx=skin_type_res["class_index"],
            skin_type_label=skin_type_res["label"],
            pimples_idx=pimples_res["class_index"],
            dark_circles_idx=dark_circles_res["class_index"],
            fatigue_idx=fatigue_res["class_index"],
            redness_idx=redness_res["class_index"],
        )

        face_health = {
            "overall_score": overall_health,
            "overall_grade": health_grade,
            "roi_source": feat_res["roi_source"],
            "detected_spots_count": int(feat_res["total_spots"]),
            "skincare_routine": skincare_routine,

            "metrics": {
                "pimples": {
                    "title": "Pimples & Acne",
                    "status": pimples_res["label"],
                    "score": pimples_res["severity_score"],
                    "confidence": pimples_res["confidence"],
                    "detail": (
                        f"{feat_res['total_spots']} candidate "
                        "spot(s) across cheeks/forehead/chin"
                    ),
                    "level": (
                        "green" if pimples_res["class_index"] == 0
                        else "yellow" if pimples_res["class_index"] == 1
                        else "red"
                    ),
                },

                "dark_circles": {
                    "title": "Dark Circles",
                    "status": dark_circles_res["label"],
                    "score": dark_circles_res["severity_score"],
                    "confidence": dark_circles_res["confidence"],
                    "detail": (
                        f"Under-eye luminance contrast "
                        f"{fd['under_eye_L_diff'] * 100:.1f}% vs cheek"
                    ),
                    "level": (
                        "green" if dark_circles_res["class_index"] == 0
                        else "yellow" if dark_circles_res["class_index"] == 1
                        else "red"
                    ),
                },

                "eye_fatigue": {
                    "title": "Under-Eye Puffiness & Fatigue",
                    "status": fatigue_res["label"],
                    "score": fatigue_res["severity_score"],
                    "confidence": fatigue_res["confidence"],
                    "detail": (
                        f"Eye openness ratio "
                        f"{fd['eye_aspect_ratio']:.2f}, "
                        f"under-eye contour "
                        f"{fd['under_eye_bag_sobel_y']:.1f}"
                    ),
                    "level": (
                        "green" if fatigue_res["class_index"] == 0
                        else "yellow" if fatigue_res["class_index"] == 1
                        else "red"
                    ),
                },

                "redness": {
                    "title": "Redness & Inflammation",
                    "status": redness_res["label"],
                    "score": redness_res["severity_score"],
                    "confidence": redness_res["confidence"],
                    "detail": (
                        f"CIE a* redness index "
                        f"{fd['skin_a_mean']:.1f} "
                        f"(R/G {fd['red_green_ratio']:.2f})"
                    ),
                    "level": (
                        "green" if redness_res["class_index"] == 0
                        else "yellow" if redness_res["class_index"] == 1
                        else "red"
                    ),
                },

                "skin_type": {
                    "title": "Skin Balance (Oiliness / Dryness)",
                    "status": skin_type_res["label"],
                    "score": oiliness_score,
                    "confidence": skin_type_res["confidence"],
                    "detail": (
                        f"Oiliness {oiliness_score}% · "
                        f"Dryness {dryness_score}% · "
                        f"Tone variance {fd['tone_unevenness']:.1f}"
                    ),
                    "level": (
                        "green" if skin_type_res["class_index"] == 1
                        else "yellow"
                    ),
                },
            },
        }

        return {
            "ok": True,
            "face_detected": True,
            "face_count": feat_res["face_count"],
            "lighting": lighting,
            "clarity": clarity,
            "brightness": brightness_int,
            "overall": f"{overall_health}/100 ({health_grade})",
            "overall_quality": overall_q,
            "face_health": face_health,
            "annotated_image": annotated_b64,
            "tips": tips,
            "disclaimer": (
                "AI computer-vision predictions are experimental "
                "and based on image features. They are intended "
                "for educational wellness demonstration only, "
                "not medical diagnosis."
            ),
        }

    except Exception as exc:
        return {
            "ok": False,
            "error": f"Image analysis failed: {str(exc)}"
        }
