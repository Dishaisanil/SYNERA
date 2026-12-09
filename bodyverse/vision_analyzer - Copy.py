
import base64
import re

import cv2
import numpy as np


def analyze_face_image(image_data):
    """
    Experimental image-processing demo.
    Detects a face region and reports basic image-quality cues.
    It does not diagnose skin or health conditions.
    """

    try:
        if not isinstance(image_data, str):
            return {"ok": False, "error": "Invalid image data."}

        # Remove the data URL header if one is present.
        image_data = re.sub(
            r"^data:image/[^;]+;base64,",
            "",
            image_data
        )

        image_bytes = base64.b64decode(image_data, validate=True)

        if len(image_bytes) > 5 * 1024 * 1024:
            return {"ok": False, "error": "Image is too large. Please use an image under 5 MB."}

        image_array = np.frombuffer(image_bytes, dtype=np.uint8)
        image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

        if image is None:
            return {"ok": False, "error": "The image could not be opened."}

        height, width = image.shape[:2]

        if width < 100 or height < 100:
            return {"ok": False, "error": "Please choose a larger, clearer image."}

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        # OpenCV's built-in frontal-face detector.
        cascade_path = (
            cv2.data.haarcascades
            + "haarcascade_frontalface_default.xml"
        )

        face_detector = cv2.CascadeClassifier(cascade_path)

        if face_detector.empty():
            return {
                "ok": False,
                "error": "Face detector could not be loaded. Check your OpenCV installation."
            }

        faces = face_detector.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(60, 60)
        )

        if len(faces) == 0:
            return {
                "ok": True,
                "face_detected": False,
                "message": "No clear frontal face was detected. Try a well-lit photo with the face facing the camera.",
                "observations": [],
                "disclaimer": (
                    "This demo may miss faces because of lighting, angle, "
                    "image quality or detector limitations."
                )
            }

        # Use the largest detected face region for basic image-quality cues.
        x, y, w, h = max(faces, key=lambda face: face[2] * face[3])
        face_gray = gray[y:y + h, x:x + w]

        brightness = float(np.mean(face_gray))
        contrast = float(np.std(face_gray))

        observations = [
            "A face region was detected in the selected image."
        ]

        if brightness < 65:
            observations.append(
                "The detected face region appears quite dark in this image. Better lighting may improve the scan."
            )
        elif brightness > 205:
            observations.append(
                "The detected face region appears very bright. Reduce direct light or glare for a clearer image."
            )
        else:
            observations.append(
                "The image brightness is within a moderate range for this basic check."
            )

        if contrast < 25:
            observations.append(
                "The image has relatively low contrast. A sharper, evenly lit photo may help."
            )
        else:
            observations.append(
                "The image has visible contrast in the detected face region."
            )

        return {
            "ok": True,
            "face_detected": True,
            "message": "The image was processed successfully.",
            "observations": observations,
            "disclaimer": (
                "Experimental computer-vision output only. This system does not "
                "detect or diagnose pimples, wrinkles, dark circles, fatigue, "
                "or any medical condition. Results depend on image quality "
                "and are not a health assessment."
            )
        }

    except Exception as error:
        return {
            "ok": False,
            "error": f"Image processing failed: {str(error)}"
        }
