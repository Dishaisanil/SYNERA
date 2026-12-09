from pathlib import Path
import cv2
import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from vision_analyzer import _patch_stats


def extract_feature_vector_from_bgr(img):
    h, w = img.shape[:2]
    cheek = _patch_stats(img, w * 0.35, h * 0.45, w * 0.65, h * 0.68)
    eye = _patch_stats(img, w * 0.35, h * 0.34, w * 0.65, h * 0.44)
    forehead = _patch_stats(img, w * 0.36, h * 0.18, w * 0.64, h * 0.30)

    if not cheek or not eye or not forehead:
        return None

    cheek_b = cheek["brightness"] + 1e-5
    darkness_ratio = max(0.0, (cheek_b - eye["brightness"]) / cheek_b)
    blemish_index = cheek["redness"] * 1.4 + cheek["dark_ratio"] * 65.0
    texture_val = 0.5 * (forehead["texture"] + eye["texture"])
    return [darkness_ratio, blemish_index, texture_val, cheek["brightness"], eye["brightness"]]


X = []
y = []

dataset_root = Path("dataset")
for label, folder_name in [(0, "class_0"), (1, "class_1"), (2, "class_2")]:
    folder = dataset_root / folder_name
    if folder.exists():
        for img_path in folder.glob("*"):
            if img_path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
                img = cv2.imread(str(img_path))
                if img is not None:
                    vec = extract_feature_vector_from_bgr(img)
                    if vec is not None:
                        X.append(vec)
                        y.append(label)

rng = np.random.default_rng(42)
for _ in range(120):
    X.append([
        float(np.clip(rng.normal(0.04, 0.02), 0.0, 0.08)),
        float(np.clip(rng.normal(7.0, 2.5), 1.0, 12.0)),
        float(np.clip(rng.normal(85.0, 20.0), 20.0, 125.0)),
        float(np.clip(rng.normal(150.0, 15.0), 90.0, 210.0)),
        float(np.clip(rng.normal(144.0, 15.0), 85.0, 205.0)),
    ])
    y.append(0)

    X.append([
        float(np.clip(rng.normal(0.13, 0.025), 0.09, 0.175)),
        float(np.clip(rng.normal(18.0, 3.0), 13.0, 23.5)),
        float(np.clip(rng.normal(190.0, 28.0), 131.0, 255.0)),
        float(np.clip(rng.normal(145.0, 15.0), 90.0, 205.0)),
        float(np.clip(rng.normal(126.0, 14.0), 75.0, 185.0)),
    ])
    y.append(1)

    X.append([
        float(np.clip(rng.normal(0.24, 0.04), 0.185, 0.40)),
        float(np.clip(rng.normal(31.0, 5.0), 24.5, 50.0)),
        float(np.clip(rng.normal(320.0, 45.0), 265.0, 500.0)),
        float(np.clip(rng.normal(140.0, 15.0), 85.0, 200.0)),
        float(np.clip(rng.normal(106.0, 14.0), 60.0, 165.0)),
    ])
    y.append(2)

clf = RandomForestClassifier(n_estimators=150, random_state=42)
clf.fit(np.array(X), np.array(y))
joblib.dump(clf, "skin_model.joblib")
print(f"Trained and saved skin_model.joblib on {len(X)} samples.")