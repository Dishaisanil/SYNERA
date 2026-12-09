"""Download MediaPipe Face Landmarker bundle and public facial skin health datasets."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO
from pathlib import Path
import time
import requests
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = BASE_DIR / "models"
DATASET_DIR = BASE_DIR / "dataset"

FACE_LANDMARKER_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
    "face_landmarker/float16/1/face_landmarker.task"
)

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Bodyverse-Trainer/1.0"})


def download_file(url: str, dest: Path, timeout: int = 30) -> bool:
    if dest.exists() and dest.stat().st_size > 0:
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(3):
        try:
            resp = SESSION.get(url, timeout=timeout)
            if resp.status_code == 200 and len(resp.content) > 0:
                dest.write_bytes(resp.content)
                return True
        except Exception:
            pass
        time.sleep(0.6 * (attempt + 1))
    return False


def download_hf_folder_images(repo_id: str, prefix_map: dict[str, Path], max_per_folder: int = 120) -> int:
    """Download image files directly from a public Hugging Face dataset repo."""
    api_url = f"https://huggingface.co/api/datasets/{repo_id}"
    info = SESSION.get(api_url, timeout=30).json()
    siblings = [s["rfilename"] for s in info.get("siblings", [])]

    tasks = []
    counts = {k: 0 for k in prefix_map}
    for rel_path in siblings:
        if not rel_path.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            continue
        for prefix, out_dir in prefix_map.items():
            if rel_path.startswith(prefix) and counts[prefix] < max_per_folder:
                counts[prefix] += 1
                safe_name = rel_path.replace("/", "_")
                url = f"https://huggingface.co/datasets/{repo_id}/resolve/main/{rel_path}"
                tasks.append((url, out_dir / safe_name))
                break

    saved = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(download_file, u, p) for u, p in tasks]
        for f in as_completed(futures):
            if f.result():
                saved += 1
    return saved


def download_hf_rows_images(
    dataset: str,
    label_map: dict[int, Path],
    max_per_label: int = 140,
    split: str = "train",
) -> int:
    """Sample labeled images via Hugging Face datasets-server API."""
    counts = {k: 0 for k in label_map}
    offset = 0
    batch = 20
    tasks = []

    while any(c < max_per_label for c in counts.values()) and offset < 3000:
        resp = SESSION.get(
            "https://datasets-server.huggingface.co/rows",
            params={
                "dataset": dataset,
                "config": "default",
                "split": split,
                "offset": offset,
                "length": batch,
            },
            timeout=30,
        )
        if resp.status_code != 200:
            break
        rows = resp.json().get("rows", [])
        if not rows:
            break

        for item in rows:
            row = item["row"]
            lbl = row.get("label")
            img_info = row.get("image") or {}
            src = img_info.get("src")
            if lbl in label_map and src and counts[lbl] < max_per_label:
                counts[lbl] += 1
                out_path = label_map[lbl] / f"{split}_{item['row_idx']}.jpg"
                tasks.append((src, out_path))

        offset += batch
        # Skip forward faster once one class fills up in ordered splits
        if counts[0] >= max_per_label and counts.get(1, max_per_label) < max_per_label:
            offset += 100

    saved = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(download_file, u, p) for u, p in tasks]
        for f in as_completed(futures):
            if f.result():
                saved += 1
    return saved


def main():
    print("1/5 Downloading MediaPipe face_landmarker.task...")
    ok = download_file(FACE_LANDMARKER_URL, MODELS_DIR / "face_landmarker.task", timeout=60)
    print(f"    face_landmarker.task: {'OK' if ok else 'FAILED'}")

    print("2/5 Downloading ACNE04 (ManuelHettich/acne04)...")
    acne_saved = download_hf_folder_images(
        "ManuelHettich/acne04",
        {
            "acne0_1024/": DATASET_DIR / "acne" / "0_clear",
            "acne1_1024/": DATASET_DIR / "acne" / "1_mild",
            "acne2_1024/": DATASET_DIR / "acne" / "2_moderate",
            "acne3_1024/": DATASET_DIR / "acne" / "3_severe",
        },
        max_per_folder=120,
    )
    print(f"    ACNE04 images ready: {acne_saved}")

    print("3/5 Downloading UniqueData (acne, under-eye bags, redness)...")
    unique_saved = download_hf_folder_images(
        "UniqueData/dermatology-dataset-acne-redness-and-bags-under-the-eyes",
        {
            "files/acne/": DATASET_DIR / "conditions" / "acne",
            "files/bags/": DATASET_DIR / "conditions" / "under_eye_bags",
            "files/redness/": DATASET_DIR / "conditions" / "redness",
        },
        max_per_folder=60,
    )
    print(f"    UniqueData images ready: {unique_saved}")

    print("4/5 Downloading Skin Type dataset (Prajantha/skintype2)...")
    skin_saved = download_hf_folder_images(
        "Prajantha/skintype2",
        {
            "train/dry/": DATASET_DIR / "skin_type" / "dry",
            "valid/dry/": DATASET_DIR / "skin_type" / "dry",
            "train/combination/": DATASET_DIR / "skin_type" / "combination",
            "valid/combination/": DATASET_DIR / "skin_type" / "combination",
            "train/oily/": DATASET_DIR / "skin_type" / "oily",
            "valid/oily/": DATASET_DIR / "skin_type" / "oily",
        },
        max_per_folder=120,
    )
    print(f"    Skin type images ready: {skin_saved}")

    print("5/5 Sampling Fatigue / Drowsiness dataset (akahana/Driver-Drowsiness-Dataset)...")
    fatigue_saved = download_hf_rows_images(
        "akahana/Driver-Drowsiness-Dataset",
        {
            0: DATASET_DIR / "fatigue" / "drowsy",
            1: DATASET_DIR / "fatigue" / "alert",
        },
        max_per_label=120,
        split="train",
    )
    print(f"    Fatigue images ready: {fatigue_saved}")
    print("Dataset preparation complete.")


if __name__ == "__main__":
    main()
