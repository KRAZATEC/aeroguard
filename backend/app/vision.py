import os, math
from datetime import timedelta
from pathlib import Path
import cv2 as cv
import numpy as np
from fastapi import HTTPException
from .schemas import Frame, Object
from .db import root

cv.setNumThreads(1)


class Yolo:
    def __init__(self, path):
        self.net = cv.dnn.readNetFromONNX(path)
        self.size = (
            (640, 480) if Path(path).name == "aeroguard-480.onnx" else (640, 640)
        )

    def setInput(self, blob):
        self.net.setInput(blob)

    def forward(self):
        return self.net.forward()


def detector():
    path = os.getenv("YOLO_ONNX")
    if path and Path(path).is_file():
        try:
            return Yolo(path)
        except cv.error:
            pass


def detect(net, img, threshold):
    h, w = img.shape[:2]
    width, height = getattr(net, "size", (640, 640))
    scale = min(width / w, height / h)
    rw, rh = max(1, round(w * scale)), max(1, round(h * scale))
    dx, dy = (width - rw) // 2, (height - rh) // 2
    resized = cv.resize(img, (rw, rh))
    padded = cv.copyMakeBorder(
        resized,
        dy,
        height - rh - dy,
        dx,
        width - rw - dx,
        cv.BORDER_CONSTANT,
        value=(114, 114, 114),
    )
    net.setInput(cv.dnn.blobFromImage(padded, 1 / 255, (width, height), swapRB=True))
    out = net.forward()[0]
    if out.shape[0] != 84:
        raise ValueError("Expected COCO v8 export")
    labels = {0: "person", 2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}
    result = []
    for cls, name in labels.items():
        scores = out[4 + cls]
        mask = (out[4:].argmax(axis=0) == cls) & (scores >= threshold)
        boxes = out[:4, mask].T.copy()
        boxes[:, :2] -= (dx, dy)
        boxes /= scale
        boxes[:, :2] -= boxes[:, 2:] / 2
        for j in np.asarray(
            cv.dnn.NMSBoxes(boxes.tolist(), scores[mask].tolist(), threshold, 0.45)
        ).flatten()[:20]:
            x, y, a, b = boxes[j]
            left, top, right, bottom = np.clip(
                [x / w, y / h, (x + a) / w, (y + b) / h], 0, 1
            )
            if right > left and bottom > top:
                result.append(
                    Object(
                        object_class="person" if cls == 0 else "vehicle",
                        attributes={"type": name},
                        bounding_box=(left, top, right, bottom),
                        confidence=float(scores[mask][j]),
                    )
                )
    return result


def samples(path, sid, start, zone, r):
    cap = cv.VideoCapture(str(path), cv.CAP_FFMPEG, [cv.CAP_PROP_N_THREADS, 1])
    net = detector()
    try:
        fps = cap.get(cv.CAP_PROP_FPS)
        if not cap.isOpened() or not math.isfinite(fps) or not 0 < fps <= 240:
            raise HTTPException(422, "Unsupported or corrupt clip")
        if (
            cap.get(cv.CAP_PROP_FRAME_WIDTH) * cap.get(cv.CAP_PROP_FRAME_HEIGHT)
            > 8294400
        ):
            raise HTTPException(422, "Maximum resolution is 4K")
        for i in range(12 if os.getenv("PUBLIC_DEMO") == "1" else 120):
            pos = round(i * r.sample_seconds * fps)
            if i:
                cap.set(cv.CAP_PROP_POS_FRAMES, pos)
            ok, img = cap.read()
            if not ok:
                if not i:
                    raise HTTPException(422, "No readable frames")
                if pos < cap.get(cv.CAP_PROP_FRAME_COUNT) - 1:
                    yield (
                        Frame(
                            session_id=sid,
                            timestamp=start + timedelta(seconds=pos / fps),
                            frame_number=i + 1,
                            zone_id=zone,
                            objects=[],
                            description="Decoder stopped early",
                            processing_status="failed",
                        ),
                        None,
                    )
                break
            h, w = img.shape[:2]
            if w > 1280:
                img = cv.resize(img, (1280, round(h * 1280 / w)))
            name = f"{sid}-{i}.jpg"
            failed = not cv.imwrite(str(root / name), img)
            objects = []
            if net is not None:
                try:
                    objects = detect(net, img, r.confidence)
                except (ValueError, IndexError, cv.error):
                    net = None
                    failed = True
            desc = ", ".join(x.attributes["type"] for x in objects) or (
                "No detections" if net is not None else "Detector unavailable"
            )
            yield (
                Frame(
                    session_id=sid,
                    timestamp=start + timedelta(seconds=pos / fps),
                    frame_number=i + 1,
                    zone_id=zone,
                    description=desc,
                    objects=objects,
                    processing_status="failed" if failed else "processed",
                ),
                name if (root / name).exists() else None,
            )
    finally:
        cap.release()
