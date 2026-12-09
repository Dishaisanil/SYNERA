
import base64
import binascii
import re

import cv2
import numpy as np

MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_DATA_URL_RE = re.compile(r"^data:image/(jpeg|jpg|png|webp);base64,", re.IGNORECASE)
ANY_DATA_URL_RE = re.compile(r"^data:([^;]+);base64,", re.IGNORECASE)

DISCLAIMER_TEXT = (
    "Educational image-quality demonstration only. This scanner checks face "
    "visibility, brightness, lighting, and sharpness using OpenCV. It does not "
    "detect or diagnose acne, dark circles, wrinkles, fatigue, diseases, or any "
    "medical condition, and is not a health assessment."
)


def _classify_lighting(region_gray: np.ndarray) -> tuple[str, float, list[str]]:
    """Evaluate brightness and lighting balance on a grayscale image region."""
    brightness = float(np.mean(region_gray))
    contrast = float(np.std(region_gray))

    h, w = region_gray.shape[:2]
    half_w = max(1, w // 2)
    left_mean = float(np.mean(region_gray[:, :half_w]))
    right_mean = float(np.mean(region_gray[:, half_w:]))
    side_diff = abs(left_mean - right_mean)

    overexposed_ratio = float(np.mean(region_gray > 242))
    underexposed_ratio = float(np.mean(region_gray < 28))

    tips = []
    if brightness < 60 or underexposed_ratio > 0.45:
        lighting = "Too Dark"
        tips.append("Move to a brighter area or face a light source to improve visibility.")
    elif brightness < 85:
        lighting = "Dim"
        tips.append("Increase ambient lighting slightly for clearer facial detail.")
    elif brightness > 210 or overexposed_ratio > 0.35:
        lighting = "Too Bright / Glare"
        tips.append("Reduce direct glare or strong backlighting for a more balanced exposure.")
    elif side_diff > 45:
        lighting = "Uneven Lighting"
        tips.append("Face the light source directly so both sides of your face are evenly lit.")
    else:
        lighting = "Balanced"

    if contrast < 24:
        tips.append("Low tonal contrast detected; avoid hazy lenses or flat dim lighting.")

    return lighting, round(brightness, 1), tips


def _classify_clarity(region_gray: np.ndarray) -> tuple[str, float, list[str]]:
    """Estimate image sharpness using OpenCV Laplacian variance."""
    # Resize large regions to a consistent width so sharpness thresholds stay stable.
    h, w = region_gray.shape[:2]
    if w > 320:
        scale = 320.0 / w
        sample = cv2.resize(region_gray, (320, max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    else:
        sample = region_gray

    laplacian_var = float(cv2.Laplacian(sample, cv2.CV_64F).var())
    tips = []

    if laplacian_var < 45.0:
        clarity = "Blurry"
        tips.append("Hold the camera steady, clean the lens, and allow autofocus to settle.")
    elif laplacian_var < 110.0:
        clarity = "Moderate"
        tips.append("Slightly sharper focus or steadier framing can improve clarity.")
    else:
        clarity = "Sharp"

    return clarity, round(laplacian_var, 1), tips


def analyze_face_image(image_data):
    """
    Educational computer-vision image-quality analyzer.
    Detects frontal faces with OpenCV Haar Cascade and evaluates brightness,
    lighting balance, and sharpness/clarity in memory without saving images.
    """
    try:
        if not isinstance(image_data, str) or not image_data.strip():
            return {"ok": False, "error": "Invalid or empty image data.", "status_code": 400}

        cleaned = image_data.strip()

        if cleaned.startswith("data:"):
            if not ALLOWED_DATA_URL_RE.match(cleaned):
                return {
                    "ok": False,
                    "error": "Unsupported image format. Please use JPEG, PNG, or WEBP.",
                    "status_code": 400,
                }
            cleaned = ALLOWED_DATA_URL_RE.sub("", cleaned, count=1)

        # Guard against oversized payloads before base64 decoding.
        if len(cleaned) > int(MAX_IMAGE_BYTES * 1.45):
            return {
                "ok": False,
                "error": "Image is too large. Please use an image under 5 MB.",
                "status_code": 400,
            }

        try:
            image_bytes = base64.b64decode(cleaned, validate=True)
        except (binascii.Error, ValueError):
            return {
                "ok": False,
                "error": "Invalid base64 image encoding.",
                "status_code": 400,
            }

        if not image_bytes:
            return {"ok": False, "error": "Uploaded image is empty.", "status_code": 400}

        if len(image_bytes) > MAX_IMAGE_BYTES:
            return {
                "ok": False,
                "error": "Image is too large. Please use an image under 5 MB.",
                "status_code": 400,
            }

        image_array = np.frombuffer(image_bytes, dtype=np.uint8)
        image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

        if image is None or image.size == 0:
            return {
                "ok": False,
                "error": "The file could not be decoded as a valid image.",
                "status_code": 400,
            }

        height, width = image.shape[:2]
        if width < 100 or height < 100:
            return {
                "ok": False,
                "error": "Image resolution is too small (minimum 100x100 pixels).",
                "status_code": 400,
            }

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        equalized = cv2.equalizeHist(gray)

        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        face_detector = cv2.CascadeClassifier(cascade_path)

        if face_detector.empty():
            return {
                "ok": False,
                "error": "Face detector cascade could not be loaded.",
                "status_code": 500,
            }

        min_face = max(48, min(width, height) // 10)
        faces = face_detector.detectMultiScale(
            equalized,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(min_face, min_face),
        )

        face_count = int(len(faces))
        face_detected = face_count > 0
        tips = []
        observations = []

        if face_detected:
            x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
            region_gray = gray[y:y + h, x:x + w]
            face_area_ratio = (w * h) / float(width * height)

            if face_count == 1:
                if face_area_ratio < 0.04:
                    face_visibility = "1 face detected (distant)"
                    tips.append("Move slightly closer to the camera so your face fills more of the frame.")
                else:
                    face_visibility = "Clear (1 face detected)"
            else:
                face_visibility = f"{face_count} faces detected"
                tips.append("Multiple faces detected. Keep one face centered for clearest framing.")

            observations.append(f"Detected {face_count} frontal face(s) in the frame.")
        else:
            region_gray = gray
            face_visibility = "No frontal face detected"
            observations.append("No clear frontal face was detected in the frame.")
            tips.append("Center one frontal face toward the camera with unobstructed visibility.")

        lighting, brightness, lighting_tips = _classify_lighting(region_gray)
        clarity, sharpness_score, clarity_tips = _classify_clarity(region_gray)
        contrast = round(float(np.std(region_gray)), 1)

        tips.extend(lighting_tips)
        tips.extend(clarity_tips)

        if not face_detected or lighting in ("Too Dark", "Too Bright / Glare") or clarity == "Blurry":
            overall = "Needs Improvement"
        elif lighting == "Balanced" and clarity == "Sharp" and face_count == 1 and contrast >= 24:
            overall = "Good"
        else:
            overall = "Fair"

        if not tips:
            tips.append("Lighting, focus, and face visibility are well balanced for this quality check.")

        observations.append(f"Brightness measured at {brightness}/255 ({lighting}).")
        observations.append(f"Image sharpness measured as {clarity} (Laplacian variance {sharpness_score}).")

        return {
            "ok": True,
            "face_detected": face_detected,
            "face_count": face_count,
            "face_visibility": face_visibility,
            "brightness": brightness,
            "lighting": lighting,
            "clarity": clarity,
            "sharpness_score": sharpness_score,
            "contrast": contrast,
            "overall": overall,
            "tips": tips,
            "observations": observations,
            "message": (
                "Image quality analysis completed."
                if face_detected
                else "No frontal face detected; full-frame image quality metrics computed."
            ),
            "disclaimer": DISCLAIMER_TEXT,
        }

    except Exception as error:
        return {
            "ok": False,
            "error": f"Image processing failed: {str(error)}",
            "status_code": 500,
        }


# Backward-compatible alias if any script imports the older name.
analyze_face_and_body = analyze_face_image

