"""Fetch one pinned YOLOv8n COCO model. No pickle or executable code."""

from pathlib import Path
import hashlib, time
import httpx

URL = "https://huggingface.co/unileon-robotics/YOLO8-ONNX/resolve/66e5888954d3454da709847e77b36df31f756aa9/yolov8n.onnx"
SHA = "fa2c856b0effedce4f49fffd121f438247a64c8f633bf0e6d5e5960e869ccc5a"
path = Path(__file__).resolve().parents[1] / "data/models/aeroguard-480.onnx"
path.parent.mkdir(parents=True, exist_ok=True)
if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
    for i in range(3):
        try:
            r = httpx.get(URL, follow_redirects=True, timeout=90)
            r.raise_for_status()
            if hashlib.sha256(r.content).hexdigest() != SHA:
                raise RuntimeError("Unexpected model digest")
            path.write_bytes(r.content)
            break
        except httpx.HTTPError:
            if i == 2:
                raise RuntimeError("Model unavailable") from None
            time.sleep(2**i)
print("YOLOv8n verified · 640 x 480")
