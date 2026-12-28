"""Lazy OpenCV camera + orange target detector. Imports cv2 only when hardware vision is used."""
from dataclasses import dataclass
from typing import Optional

from .config import CameraConfig


@dataclass
class TargetDetection:
    cx: float
    cy: float
    radius: float
    area: float
    confidence: float
    frame_width: int
    frame_height: int


class VisionUnavailableError(RuntimeError):
    pass


class Camera:
    def __init__(self, cfg: CameraConfig):
        try:
            import cv2  # type: ignore
            import numpy  # noqa: F401
        except Exception as exc:
            raise VisionUnavailableError(
                "OpenCV + NumPy are required for real camera vision: pip install -r software/requirements.txt"
            ) from exc
        self.cv2 = cv2
        self.cfg = cfg
        self.cap = cv2.VideoCapture(cfg.index)
        if not self.cap.isOpened():
            raise VisionUnavailableError(f"could not open camera index {cfg.index}")
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, cfg.width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg.height)
        self.cap.set(cv2.CAP_PROP_FPS, cfg.fps)

    def read(self):
        ok, frame = self.cap.read()
        if not ok or frame is None:
            return None
        return frame

    def close(self) -> None:
        self.cap.release()


def detect_orange_target(frame_bgr, cfg: CameraConfig) -> Optional[TargetDetection]:
    """Find the largest orange blob in a BGR frame. Returns None when absent/too small."""
    try:
        import cv2  # type: ignore
        import numpy as np  # type: ignore
    except Exception as exc:
        raise VisionUnavailableError(
            "OpenCV + NumPy are required for real camera vision: pip install -r software/requirements.txt"
        ) from exc
    if frame_bgr is None:
        return None
    h, w = frame_bgr.shape[:2]
    hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    lower = np.array(cfg.hsv_lower, dtype=np.uint8)
    upper = np.array(cfg.hsv_upper, dtype=np.uint8)
    mask = cv2.inRange(hsv, lower, upper)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    c = max(contours, key=cv2.contourArea)
    area = float(cv2.contourArea(c))
    frame_area = float(w * h)
    if area < cfg.min_area_px or area > cfg.max_area_fraction * frame_area:
        return None
    (cx, cy), radius = cv2.minEnclosingCircle(c)
    perimeter = cv2.arcLength(c, True)
    circularity = 4.0 * 3.141592653589793 * area / (perimeter * perimeter) if perimeter > 0 else 0.0
    confidence = max(0.0, min(1.0, 0.5 * circularity + 0.5 * min(1.0, area / max(cfg.min_area_px * 4.0, 1.0))))
    return TargetDetection(cx=float(cx), cy=float(cy), radius=float(radius), area=area,
                           confidence=float(confidence), frame_width=w, frame_height=h)
