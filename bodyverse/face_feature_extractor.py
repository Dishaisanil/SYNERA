"""Facial landmark ROI and skin-health computer vision feature extractor."""

from __future__ import annotations

from pathlib import Path
import threading
import cv2
import numpy as np

try:
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision as mp_vision
    HAS_MEDIAPIPE = True
except Exception:
    HAS_MEDIAPIPE = False

BASE_DIR = Path(__file__).resolve().parent
LANDMARKER_PATH = BASE_DIR / "models" / "face_landmarker.task"

FEATURE_NAMES = [
    # Under-eye dark circles
    "under_eye_L_diff",
    "under_eye_a_diff",
    "under_eye_b_diff",
    "under_eye_delta_e",
    "under_eye_dark_pixel_ratio",
    # Under-eye puffiness & fatigue
    "under_eye_bag_sobel_y",
    "under_eye_bag_contrast",
    "eye_aspect_ratio",
    "blend_eye_squint",
    "blend_eye_blink",
    "blend_brow_down",
    # Pimples / acne / blemishes
    "lesion_count_norm",
    "lesion_area_ratio",
    "red_spot_peak_z",
    "red_spot_ratio",
    "dark_spot_ratio",
    "dog_energy",
    # Redness / inflammation
    "skin_a_mean",
    "skin_a_p90",
    "skin_a_std",
    "red_green_ratio",
    "tzone_cheek_red_diff",
    # Oiliness / shine
    "tzone_shine_ratio",
    "cheek_shine_ratio",
    "tzone_L_excess",
    "tzone_L_p95_p50",
    # Dryness / texture / tone evenness
    "skin_laplacian_var",
    "skin_grad_mean",
    "skin_saturation_mean",
    "tone_unevenness",
    # Image quality
    "face_brightness",
    "face_contrast",
]

_LANDMARKER = None
_LANDMARKER_LOCK = threading.Lock()
_FACE_CASCADE = None


def _get_face_cascade():
    global _FACE_CASCADE
    if _FACE_CASCADE is None:
        path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        _FACE_CASCADE = cv2.CascadeClassifier(path)
    return _FACE_CASCADE


def _get_landmarker():
    global _LANDMARKER
    if not HAS_MEDIAPIPE or not LANDMARKER_PATH.exists():
        return None
    if _LANDMARKER is None:
        with _LANDMARKER_LOCK:
            if _LANDMARKER is None:
                base_options = mp_python.BaseOptions(
                    model_asset_path=str(LANDMARKER_PATH)
                )
                options = mp_vision.FaceLandmarkerOptions(
                    base_options=base_options,
                    running_mode=mp_vision.RunningMode.IMAGE,
                    num_faces=1,
                    min_face_detection_confidence=0.4,
                    min_face_presence_confidence=0.4,
                    output_face_blendshapes=True,
                )
                _LANDMARKER = mp_vision.FaceLandmarker.create_from_options(options)
    return _LANDMARKER


def _clamp_box(x1: int, y1: int, x2: int, y2: int, w: int, h: int) -> tuple[int, int, int, int] | None:
    x1 = max(0, min(w - 1, int(x1)))
    x2 = max(0, min(w, int(x2)))
    y1 = max(0, min(h - 1, int(y1)))
    y2 = max(0, min(h, int(y2)))
    if x2 - x1 < 8 or y2 - y1 < 8:
        return None
    return (x1, y1, x2, y2)


def _points_box(pts: np.ndarray, indices: list[int], pad_x: float, pad_y: float, w: int, h: int):
    sub = pts[indices]
    x1, y1 = sub.min(axis=0)
    x2, y2 = sub.max(axis=0)
    bw = max(1.0, x2 - x1)
    bh = max(1.0, y2 - y1)
    return _clamp_box(
        x1 - bw * pad_x,
        y1 - bh * pad_y,
        x2 + bw * pad_x,
        y2 + bh * pad_y,
        w,
        h,
    )


def _eye_aspect_ratio(pts: np.ndarray, indices: list[int]) -> float:
    # indices: [outer, top1, top2, inner, bot2, bot1]
    p = pts[indices]
    v1 = np.linalg.norm(p[1] - p[5])
    v2 = np.linalg.norm(p[2] - p[4])
    h_dist = np.linalg.norm(p[0] - p[3]) + 1e-6
    return float((v1 + v2) / (2.0 * h_dist))


def _resize_max(img: np.ndarray, max_side: int = 720) -> np.ndarray:
    h, w = img.shape[:2]
    scale = max_side / max(h, w)
    if scale < 1.0:
        return cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return img


def _crop_roi(img: np.ndarray, box: tuple[int, int, int, int] | None) -> np.ndarray | None:
    if box is None:
        return None
    x1, y1, x2, y2 = box
    crop = img[y1:y2, x1:x2]
    if crop.size == 0 or crop.shape[0] < 6 or crop.shape[1] < 6:
        return None
    return crop


def _detect_blemishes_on_roi(roi_bgr: np.ndarray) -> tuple[int, float, float, float, list[tuple[int, int, int]]]:
    """Detect localized red/inflamed papule spots inside a standardized skin ROI."""
    std_w = 128
    h, w = roi_bgr.shape[:2]
    std_h = max(32, int(round(h * (std_w / max(1, w)))))
    roi = cv2.resize(roi_bgr, (std_w, std_h), interpolation=cv2.INTER_AREA)

    lab = cv2.cvtColor(roi, cv2.COLOR_BGR2LAB).astype(np.float32)
    L_ch, a_ch, _ = cv2.split(lab)

    # Difference of Gaussians highlights small spot-sized redness bumps (2-9 px)
    g_small = cv2.GaussianBlur(a_ch, (0, 0), sigmaX=1.2)
    g_large = cv2.GaussianBlur(a_ch, (0, 0), sigmaX=5.0)
    dog_a = g_small - g_large

    # Also check dark localized spots in L channel (blackheads / post-blemish marks)
    l_small = cv2.GaussianBlur(L_ch, (0, 0), sigmaX=1.2)
    l_large = cv2.GaussianBlur(L_ch, (0, 0), sigmaX=5.0)
    dog_l = l_large - l_small

    # Combine inflamed bump score
    score_map = np.maximum(dog_a, 0.0) + 0.35 * np.maximum(dog_l - 2.0, 0.0)
    med_a = float(np.median(a_ch))

    # Candidate lesion mask: elevated local redness bump & above skin baseline a*
    mask = ((dog_a > 2.6) & (a_ch > med_a + 2.5)).astype(np.uint8) * 255
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

    num_labels, _, stats, centroids = cv2.connectedComponentsWithStats(mask)
    spots: list[tuple[int, int, int]] = []
    lesion_pixels = 0
    roi_area = float(std_w * std_h)

    for idx in range(1, num_labels):
        area = int(stats[idx, cv2.CC_STAT_AREA])
        bw = int(stats[idx, cv2.CC_STAT_WIDTH])
        bh = int(stats[idx, cv2.CC_STAT_HEIGHT])
        aspect = max(bw, bh) / max(1, min(bw, bh))
        # Reject single-pixel noise or large linear shadows/hair
        if 4 <= area <= int(roi_area * 0.08) and aspect <= 2.6:
            lesion_pixels += area
            cx = int(round(centroids[idx][0] * (w / std_w)))
            cy = int(round(centroids[idx][1] * (h / std_h)))
            radius = max(4, int(round(np.sqrt(area / np.pi) * (w / std_w))))
            spots.append((cx, cy, radius))

    dog_energy = float(np.mean(np.abs(dog_a)))
    return len(spots), lesion_pixels / max(1.0, roi_area), dog_energy, float(np.percentile(a_ch, 95) - med_a), spots


def extract_face_features(bgr_img: np.ndarray) -> dict:
    """
    Extract facial ROIs, 32 skin-health features, image quality metrics, and spot coordinates.

    Returns a dictionary containing:
      - ok (bool)
      - face_detected (bool)
      - face_count (int)
      - roi_source ("mediapipe" | "haar" | "crop_fallback")
      - feature_vector (np.ndarray shape (32,))
      - feature_dict (dict[str, float])
      - quality (dict: brightness, contrast, sharpness)
      - rois (dict of bounding boxes)
      - spots (list of (x, y, r) detected blemish markers in resized image coords)
      - working_image (np.ndarray resized BGR image matching rois/spots)
    """
    if bgr_img is None or bgr_img.size == 0:
        return {"ok": False, "error": "Empty image."}

    img = _resize_max(bgr_img, max_side=720)
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Count frontal faces with Haar for multi-face awareness
    face_count = 0
    haar_box = None
    cascade = _get_face_cascade()
    if cascade is not None and not cascade.empty():
        faces = cascade.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=5, minSize=(50, 50)
        )
        face_count = int(len(faces))
        if face_count > 0:
            fx, fy, fw, fh = max(faces, key=lambda f: f[2] * f[3])
            haar_box = (int(fx), int(fy), int(fx + fw), int(fy + fh))

    roi_source = "crop_fallback"
    face_box = (0, 0, w, h)
    ear_val = 0.28
    blend_squint = 0.15
    blend_blink = 0.08
    blend_brow = 0.10
    rois: dict[str, tuple[int, int, int, int]] = {}

    # 1) Try MediaPipe FaceLandmarker (478 3D points + blendshapes)
    landmarker = _get_landmarker()
    if landmarker is not None:
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        try:
            result = landmarker.detect(mp_image)
        except Exception:
            result = None

        if result and result.face_landmarks:
            roi_source = "mediapipe"
            face_count = max(face_count, len(result.face_landmarks))
            lm = result.face_landmarks[0]
            pts = np.array([[p.x * w, p.y * h] for p in lm], dtype=np.float32)

            fx1, fy1 = pts.min(axis=0)
            fx2, fy2 = pts.max(axis=0)
            face_box = _clamp_box(fx1, fy1, fx2, fy2, w, h) or (0, 0, w, h)
            face_h = max(1.0, face_box[3] - face_box[1])

            # Eye aspect ratios
            left_ear = _eye_aspect_ratio(pts, [33, 160, 158, 133, 153, 144])
            right_ear = _eye_aspect_ratio(pts, [362, 385, 387, 263, 373, 380])
            ear_val = 0.5 * (left_ear + right_ear)

            # Blendshapes if present
            if result.face_blendshapes:
                bs = {b.category_name: float(b.score) for b in result.face_blendshapes[0]}
                blend_squint = 0.5 * (bs.get("eyeSquintLeft", 0.0) + bs.get("eyeSquintRight", 0.0))
                blend_blink = 0.5 * (bs.get("eyeBlinkLeft", 0.0) + bs.get("eyeBlinkRight", 0.0))
                blend_brow = 0.5 * (bs.get("browDownLeft", 0.0) + bs.get("browDownRight", 0.0))

            # Under-eye crescent regions directly below lower eyelids
            l_eye_x1 = float(min(pts[33][0], pts[133][0]))
            l_eye_x2 = float(max(pts[33][0], pts[133][0]))
            l_eye_bot = float(max(pts[144][1], pts[145][1], pts[153][1]))
            l_ue = _clamp_box(
                l_eye_x1 - 0.02 * face_h,
                l_eye_bot + 0.012 * face_h,
                l_eye_x2 + 0.02 * face_h,
                l_eye_bot + 0.095 * face_h,
                w,
                h,
            )

            r_eye_x1 = float(min(pts[362][0], pts[263][0]))
            r_eye_x2 = float(max(pts[362][0], pts[263][0]))
            r_eye_bot = float(max(pts[373][1], pts[374][1], pts[380][1]))
            r_ue = _clamp_box(
                r_eye_x1 - 0.02 * face_h,
                r_eye_bot + 0.012 * face_h,
                r_eye_x2 + 0.02 * face_h,
                r_eye_bot + 0.095 * face_h,
                w,
                h,
            )

            l_cheek = _points_box(pts, [118, 50, 205, 187, 123, 116], -0.05, -0.05, w, h)
            r_cheek = _points_box(pts, [347, 280, 425, 411, 352, 345], -0.05, -0.05, w, h)
            forehead = _points_box(pts, [105, 107, 336, 334, 10, 109, 338], -0.08, -0.05, w, h)
            tzone = _points_box(pts, [168, 6, 197, 195, 5, 4, 45, 275], 0.05, 0.0, w, h)
            chin = _points_box(pts, [18, 200, 199, 175, 152, 148, 377], -0.05, -0.05, w, h)

            for name, box in [
                ("left_under_eye", l_ue),
                ("right_under_eye", r_ue),
                ("left_cheek", l_cheek),
                ("right_cheek", r_cheek),
                ("forehead", forehead),
                ("tzone", tzone),
                ("chin", chin),
            ]:
                if box is not None:
                    rois[name] = box

    # 2) Haar fallback if MediaPipe didn't find landmarks
    if roi_source != "mediapipe":
        if haar_box is not None:
            roi_source = "haar"
            face_box = haar_box
        fx1, fy1, fx2, fy2 = face_box
        fw = fx2 - fx1
        fh = fy2 - fy1
        rois = {
            "left_under_eye": _clamp_box(fx1 + 0.18 * fw, fy1 + 0.36 * fh, fx1 + 0.42 * fw, fy1 + 0.46 * fh, w, h),
            "right_under_eye": _clamp_box(fx1 + 0.58 * fw, fy1 + 0.36 * fh, fx1 + 0.82 * fw, fy1 + 0.46 * fh, w, h),
            "left_cheek": _clamp_box(fx1 + 0.15 * fw, fy1 + 0.48 * fh, fx1 + 0.38 * fw, fy1 + 0.72 * fh, w, h),
            "right_cheek": _clamp_box(fx1 + 0.62 * fw, fy1 + 0.48 * fh, fx1 + 0.85 * fw, fy1 + 0.72 * fh, w, h),
            "forehead": _clamp_box(fx1 + 0.25 * fw, fy1 + 0.12 * fh, fx1 + 0.75 * fw, fy1 + 0.28 * fh, w, h),
            "tzone": _clamp_box(fx1 + 0.40 * fw, fy1 + 0.30 * fh, fx1 + 0.60 * fw, fy1 + 0.62 * fh, w, h),
            "chin": _clamp_box(fx1 + 0.34 * fw, fy1 + 0.76 * fh, fx1 + 0.66 * fw, fy1 + 0.92 * fh, w, h),
        }
        rois = {k: v for k, v in rois.items() if v is not None}

    rois["face"] = face_box
    face_detected = roi_source in ("mediapipe", "haar")

    # Convert full image once to LAB and HSV for fast ROI slicing
    lab_img = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    hsv_img = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)

    def _stats(box_key: str):
        box = rois.get(box_key)
        crop_bgr = _crop_roi(img, box)
        if crop_bgr is None:
            return None
        x1, y1, x2, y2 = box
        crop_lab = lab_img[y1:y2, x1:x2]
        crop_hsv = hsv_img[y1:y2, x1:x2]
        crop_gray = gray[y1:y2, x1:x2].astype(np.float32)

        L, a, b = cv2.split(crop_lab)
        _, S, V = cv2.split(crop_hsv)
        B, G, R = cv2.split(crop_bgr.astype(np.float32))

        sobel_y = cv2.Sobel(L, cv2.CV_32F, 0, 1, ksize=3)
        sobel_x = cv2.Sobel(L, cv2.CV_32F, 1, 0, ksize=3)
        grad_mag = np.sqrt(sobel_x ** 2 + sobel_y ** 2)
        lap_var = float(cv2.Laplacian(crop_gray, cv2.CV_32F).var())

        # Specular shine ratio: bright & low saturation relative to skin
        shine_mask = (V > max(185.0, float(np.median(V)) + 28.0)) & (S < 70.0)

        return {
            "L_mean": float(np.mean(L)),
            "L_std": float(np.std(L)),
            "L_p95_p50": float(np.percentile(L, 95) - np.percentile(L, 50)),
            "a_mean": float(np.mean(a)),
            "a_p90": float(np.percentile(a, 90)),
            "a_std": float(np.std(a)),
            "b_mean": float(np.mean(b)),
            "S_mean": float(np.mean(S)),
            "rg_ratio": float(np.mean(R) / max(1.0, float(np.mean(G)))),
            "shine_ratio": float(np.mean(shine_mask)),
            "sobel_y": float(np.mean(np.abs(sobel_y))),
            "grad_mean": float(np.mean(grad_mag)),
            "lap_var": lap_var,
            "L_arr": L,
            "a_arr": a,
            "bgr": crop_bgr,
            "box": box,
        }

    st_l_ue = _stats("left_under_eye")
    st_r_ue = _stats("right_under_eye")
    st_l_ch = _stats("left_cheek")
    st_r_ch = _stats("right_cheek")
    st_fh = _stats("forehead")
    st_tz = _stats("tzone")
    st_chin = _stats("chin")
    st_face = _stats("face")

    ue_list = [s for s in (st_l_ue, st_r_ue) if s is not None]
    ch_list = [s for s in (st_l_ch, st_r_ch) if s is not None]
    skin_list = [s for s in (st_l_ch, st_r_ch, st_fh, st_chin) if s is not None]
    if not skin_list and st_face is not None:
        skin_list = [st_face]
    if not ch_list:
        ch_list = skin_list
    if not ue_list:
        ue_list = skin_list

    # Cheek & under-eye aggregates
    cheek_L = float(np.mean([s["L_mean"] for s in ch_list]))
    cheek_a = float(np.mean([s["a_mean"] for s in ch_list]))
    cheek_b = float(np.mean([s["b_mean"] for s in ch_list]))
    cheek_L_std = float(np.mean([s["L_std"] for s in ch_list]))

    ue_L = float(np.mean([s["L_mean"] for s in ue_list]))
    ue_a = float(np.mean([s["a_mean"] for s in ue_list]))
    ue_b = float(np.mean([s["b_mean"] for s in ue_list]))
    ue_L_std = float(np.mean([s["L_std"] for s in ue_list]))
    ue_sobel_y = float(np.mean([s["sobel_y"] for s in ue_list]))

    under_eye_L_diff = (cheek_L - ue_L) / max(1.0, cheek_L)
    under_eye_a_diff = ue_a - cheek_a
    under_eye_b_diff = cheek_b - ue_b
    under_eye_delta_e = float(np.sqrt((cheek_L - ue_L) ** 2 + (cheek_a - ue_a) ** 2 + (cheek_b - ue_b) ** 2))
    under_eye_dark_pixel_ratio = float(
        np.mean([np.mean(s["L_arr"] < (cheek_L - 12.0)) for s in ue_list])
    )
    under_eye_bag_contrast = ue_L_std / max(1.0, cheek_L_std)

    # Pimples / blemishes across cheek, forehead, chin ROIs
    total_spots = 0
    area_ratios = []
    dog_energies = []
    peak_zs = []
    all_spots: list[tuple[int, int, int]] = []
    red_spot_ratios = []
    dark_spot_ratios = []

    skin_median_a = float(np.median(np.concatenate([s["a_arr"].ravel() for s in skin_list])))
    skin_median_L = float(np.median(np.concatenate([s["L_arr"].ravel() for s in skin_list])))

    for s in skin_list:
        n_spots, area_r, dog_e, peak_z, roi_spots = _detect_blemishes_on_roi(s["bgr"])
        total_spots += n_spots
        area_ratios.append(area_r)
        dog_energies.append(dog_e)
        peak_zs.append(peak_z)
        x1, y1, _, _ = s["box"]
        for cx, cy, rad in roi_spots:
            all_spots.append((x1 + cx, y1 + cy, rad))
        red_spot_ratios.append(float(np.mean(s["a_arr"] > skin_median_a + 9.0)))
        dark_spot_ratios.append(float(np.mean(s["L_arr"] < skin_median_L - 18.0)))

    lesion_count_norm = float(total_spots) / max(1.0, float(len(skin_list)))
    lesion_area_ratio = float(np.mean(area_ratios))
    red_spot_peak_z = float(np.mean(peak_zs))
    red_spot_ratio = float(np.mean(red_spot_ratios))
    dark_spot_ratio = float(np.mean(dark_spot_ratios))
    dog_energy = float(np.mean(dog_energies))

    # Redness / inflammation
    skin_a_mean = float(np.mean([s["a_mean"] for s in skin_list]))
    skin_a_p90 = float(np.mean([s["a_p90"] for s in skin_list]))
    skin_a_std = float(np.mean([s["a_std"] for s in skin_list]))
    red_green_ratio = float(np.mean([s["rg_ratio"] for s in skin_list]))
    tz_ref = st_tz or st_fh or skin_list[0]
    tzone_cheek_red_diff = tz_ref["a_mean"] - cheek_a

    # Oiliness / T-zone shine
    tzone_list = [s for s in (st_tz, st_fh) if s is not None] or skin_list
    tzone_shine_ratio = float(np.mean([s["shine_ratio"] for s in tzone_list]))
    cheek_shine_ratio = float(np.mean([s["shine_ratio"] for s in ch_list]))
    tzone_L_mean = float(np.mean([s["L_mean"] for s in tzone_list]))
    tzone_L_excess = (tzone_L_mean - cheek_L) / max(1.0, cheek_L)
    tzone_L_p95_p50 = float(np.mean([s["L_p95_p50"] for s in tzone_list]))

    # Dryness / texture / tone evenness
    skin_laplacian_var = float(np.mean([s["lap_var"] for s in skin_list]))
    skin_grad_mean = float(np.mean([s["grad_mean"] for s in skin_list]))
    skin_saturation_mean = float(np.mean([s["S_mean"] for s in skin_list]))
    zone_means = np.array([[s["L_mean"], s["a_mean"], s["b_mean"]] for s in skin_list])
    tone_unevenness = float(np.mean(np.std(zone_means, axis=0))) if len(zone_means) > 1 else 0.0

    # Image quality on face box
    fx1, fy1, fx2, fy2 = face_box
    face_gray = gray[fy1:fy2, fx1:fx2]
    face_brightness = float(np.mean(face_gray))
    face_contrast = float(np.std(face_gray))
    face_sharpness = float(cv2.Laplacian(face_gray, cv2.CV_64F).var())

    feature_dict = {
        "under_eye_L_diff": under_eye_L_diff,
        "under_eye_a_diff": under_eye_a_diff,
        "under_eye_b_diff": under_eye_b_diff,
        "under_eye_delta_e": under_eye_delta_e,
        "under_eye_dark_pixel_ratio": under_eye_dark_pixel_ratio,
        "under_eye_bag_sobel_y": ue_sobel_y,
        "under_eye_bag_contrast": under_eye_bag_contrast,
        "eye_aspect_ratio": ear_val,
        "blend_eye_squint": blend_squint,
        "blend_eye_blink": blend_blink,
        "blend_brow_down": blend_brow,
        "lesion_count_norm": lesion_count_norm,
        "lesion_area_ratio": lesion_area_ratio,
        "red_spot_peak_z": red_spot_peak_z,
        "red_spot_ratio": red_spot_ratio,
        "dark_spot_ratio": dark_spot_ratio,
        "dog_energy": dog_energy,
        "skin_a_mean": skin_a_mean,
        "skin_a_p90": skin_a_p90,
        "skin_a_std": skin_a_std,
        "red_green_ratio": red_green_ratio,
        "tzone_cheek_red_diff": tzone_cheek_red_diff,
        "tzone_shine_ratio": tzone_shine_ratio,
        "cheek_shine_ratio": cheek_shine_ratio,
        "tzone_L_excess": tzone_L_excess,
        "tzone_L_p95_p50": tzone_L_p95_p50,
        "skin_laplacian_var": skin_laplacian_var,
        "skin_grad_mean": skin_grad_mean,
        "skin_saturation_mean": skin_saturation_mean,
        "tone_unevenness": tone_unevenness,
        "face_brightness": face_brightness,
        "face_contrast": face_contrast,
    }

    vec = np.array([feature_dict[name] for name in FEATURE_NAMES], dtype=np.float32)

    return {
        "ok": True,
        "face_detected": face_detected,
        "face_count": max(1, face_count) if face_detected else 0,
        "roi_source": roi_source,
        "feature_vector": vec,
        "feature_dict": feature_dict,
        "quality": {
            "brightness": round(face_brightness, 1),
            "contrast": round(face_contrast, 1),
            "sharpness": round(face_sharpness, 1),
        },
        "rois": rois,
        "spots": all_spots,
        "total_spots": total_spots,
        "working_image": img,
    }
