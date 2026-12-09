"""End-to-end verification of the BODYVERSE Flask routes and AI face health scanner."""

import base64
from pathlib import Path
import cv2
import numpy as np

from app import app, init_db

BASE_DIR = Path(__file__).resolve().parent


def main():
    init_db()
    client = app.test_client()

    home = client.get("/")
    assert home.status_code == 200, f"GET / failed: {home.status_code}"
    assert b"faceHealthGrid" in home.data, "Missing faceHealthGrid in index.html"
    print("GET / -> 200 OK")

    samples = [
        ("acne/0_clear", BASE_DIR / "dataset/acne/0_clear"),
        ("acne/3_severe", BASE_DIR / "dataset/acne/3_severe"),
        ("under_eye_bags", BASE_DIR / "dataset/conditions/under_eye_bags"),
        ("redness", BASE_DIR / "dataset/conditions/redness"),
        ("fatigue/drowsy", BASE_DIR / "dataset/fatigue/drowsy"),
        ("skin_type/oily", BASE_DIR / "dataset/skin_type/oily"),
        ("skin_type/dry", BASE_DIR / "dataset/skin_type/dry"),
    ]

    for label, folder in samples:
        img_path = sorted(folder.glob("*"))[0]
        b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
        resp = client.post("/api/vision-scan", json={"image": f"data:image/jpeg;base64,{b64}"})
        data = resp.get_json()
        assert resp.status_code == 200 and data["ok"], f"{label} error: {data}"
        fh = data.get("face_health")
        assert fh is not None, f"{label} did not detect a face"
        m = fh["metrics"]
        sr = fh.get("skincare_routine")
        assert sr and len(sr["steps"]) >= 4, f"{label} missing skincare_routine"
        print(
            f"{label:16s} | overall={fh['overall_score']:2d} | "
            f"pimples={m['pimples']['status']}({m['pimples']['score']}%) | "
            f"dark_circles={m['dark_circles']['status']}({m['dark_circles']['score']}%) | "
            f"fatigue={m['eye_fatigue']['status']} | "
            f"redness={m['redness']['status']} | "
            f"skin={m['skin_type']['status']} | "
            f"routine_steps={len(sr['steps'])} | annotated={bool(data.get('annotated_image'))}"
        )

    # Verify /api/routine GET, POST, DELETE persistence
    r_get = client.get("/api/routine").get_json()
    assert r_get["ok"] and r_get["routine"] is not None, "Saved routine missing"
    first_step = r_get["routine"]["steps"][0]

    r_post = client.post(
        "/api/routine",
        json={
            "step_id": first_step["id"],
            "slot": first_step["slot"],
            "product_name": first_step["product_name"],
            "recommended_time": first_step["recommended_time"],
        },
    ).get_json()
    assert r_post["ok"] and first_step["id"] in r_post["completed"], "Routine check-in failed"

    r_del = client.delete(f"/api/routine?step_id={first_step['id']}").get_json()
    assert r_del["ok"] and first_step["id"] not in r_del["completed"], "Routine undo failed"
    print("Routine monitor GET/POST/DELETE -> OK")

    # Edge case: blank gray image -> no face detected cleanly
    blank = np.full((200, 200, 3), 120, dtype=np.uint8)
    _, buf = cv2.imencode(".jpg", blank)
    b64_blank = base64.b64encode(buf.tobytes()).decode("ascii")
    r_blank = client.post("/api/vision-scan", json={"image": f"data:image/jpeg;base64,{b64_blank}"}).get_json()
    assert r_blank["ok"] and r_blank["face_count"] == 0 and r_blank["face_health"] is None
    print("Blank image edge case -> ok=True, face_count=0")

    # Edge case: missing image -> 400
    r_err = client.post("/api/vision-scan", json={})
    assert r_err.status_code == 400
    print("Missing image edge case -> 400 OK")

    # Verify non-localhost HTTP redirects to localhost (same PC) or HTTPS (remote)
    r_local_ip = client.get("/", headers={"Host": "10.141.222.112:5000"}, environ_base={"REMOTE_ADDR": "127.0.0.1"})
    assert r_local_ip.status_code == 302 and r_local_ip.headers["Location"].startswith("http://localhost:5000/")
    r_remote_ip = client.get("/", headers={"Host": "10.141.222.112:5000"}, environ_base={"REMOTE_ADDR": "192.168.1.99"})
    assert r_remote_ip.status_code == 302 and r_remote_ip.headers["Location"].startswith("https://10.141.222.112:5443/")
    print("Insecure LAN IP auto-redirect -> OK")

    from ssl_utils import ensure_self_signed_cert
    cert_p, key_p = ensure_self_signed_cert()
    assert Path(cert_p).exists() and Path(key_p).exists()
    print("TLS certificate generation -> OK")
    print("All end-to-end checks passed.")


if __name__ == "__main__":
    main()
