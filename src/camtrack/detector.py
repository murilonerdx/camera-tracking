"""Person and pet detection with a YOLO ONNX model on the GPU (DirectML).

Only the classes this project cares about are reported. The model file lives
in data/models (not committed); see README for how to export it.
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np

MODEL = Path(__file__).resolve().parents[2] / "data" / "models" / "yolo11s.onnx"
# COCO class ids -> labels we track.
LABELS = {0: "person", 15: "cat", 16: "dog"}
SIZE = 640
# Pets need more confidence: in dim light a dark head can pass as a cat.
MIN_SCORE = {"person": 0.45, "cat": 0.6, "dog": 0.6}


@dataclass(frozen=True)
class Detection:
    label: str
    score: float
    box: tuple[float, float, float, float]  # x1, y1, x2, y2 normalised 0..1

    @property
    def center(self) -> tuple[float, float]:
        x1, y1, x2, y2 = self.box
        return (x1 + x2) / 2, (y1 + y2) / 2


def letterbox(image: np.ndarray) -> tuple[np.ndarray, float, int, int]:
    """Resize an RGB HxWx3 uint8 image into a SIZE square, keeping aspect."""
    from PIL import Image

    height, width = image.shape[:2]
    scale = SIZE / max(height, width)
    new_w, new_h = round(width * scale), round(height * scale)
    resized = np.asarray(Image.fromarray(image).resize((new_w, new_h), Image.BILINEAR))
    canvas = np.full((SIZE, SIZE, 3), 114, np.uint8)
    pad_x, pad_y = (SIZE - new_w) // 2, (SIZE - new_h) // 2
    canvas[pad_y:pad_y + new_h, pad_x:pad_x + new_w] = resized
    return canvas, scale, pad_x, pad_y


def _nms(boxes: np.ndarray, scores: np.ndarray, threshold: float) -> list[int]:
    order = scores.argsort()[::-1]
    keep: list[int] = []
    while order.size:
        best = order[0]
        keep.append(int(best))
        rest = order[1:]
        x1 = np.maximum(boxes[best, 0], boxes[rest, 0])
        y1 = np.maximum(boxes[best, 1], boxes[rest, 1])
        x2 = np.minimum(boxes[best, 2], boxes[rest, 2])
        y2 = np.minimum(boxes[best, 3], boxes[rest, 3])
        inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
        area = lambda b: (b[..., 2] - b[..., 0]) * (b[..., 3] - b[..., 1])
        iou = inter / (area(boxes[best]) + area(boxes[rest]) - inter + 1e-9)
        order = rest[iou < threshold]
    return keep


def decode(output: np.ndarray, scale: float, pad_x: int, pad_y: int, width: int, height: int,
           threshold: float = 0.4) -> list[Detection]:
    """Turn raw YOLO output (1, 4+80, N) into detections for tracked classes."""
    preds = output[0].T  # N x 84
    class_scores = preds[:, 4:]
    classes = class_scores.argmax(1)
    scores = class_scores[np.arange(len(classes)), classes]
    mask = (scores >= threshold) & np.isin(classes, list(LABELS))
    preds, classes, scores = preds[mask], classes[mask], scores[mask]
    if not len(preds):
        return []
    cx, cy, w, h = preds[:, 0], preds[:, 1], preds[:, 2], preds[:, 3]
    boxes = np.stack([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], 1)
    boxes[:, [0, 2]] = (boxes[:, [0, 2]] - pad_x) / scale / width
    boxes[:, [1, 3]] = (boxes[:, [1, 3]] - pad_y) / scale / height
    boxes = boxes.clip(0, 1)
    found = []
    for label_id in np.unique(classes):
        idx = np.where(classes == label_id)[0]
        for i in _nms(boxes[idx], scores[idx], 0.45):
            j = idx[i]
            label = LABELS[int(label_id)]
            if scores[j] >= MIN_SCORE.get(label, threshold):
                found.append(Detection(label, float(scores[j]), tuple(map(float, boxes[j]))))
    return found


class Detector:
    def __init__(self, model: Path = MODEL):
        import onnxruntime as ort

        self.session = ort.InferenceSession(
            str(model), providers=["DmlExecutionProvider", "CPUExecutionProvider"])
        self.input = self.session.get_inputs()[0].name

    def __call__(self, image: np.ndarray, threshold: float = 0.4) -> list[Detection]:
        height, width = image.shape[:2]
        canvas, scale, pad_x, pad_y = letterbox(image)
        blob = canvas.transpose(2, 0, 1)[None].astype(np.float32) / 255
        output = self.session.run(None, {self.input: blob})[0]
        return decode(output, scale, pad_x, pad_y, width, height, threshold)
