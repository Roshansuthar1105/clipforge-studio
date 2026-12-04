"""
services/reframe_service.py — Auto-Reframe / Face-Tracking Crop for 9:16 vertical videos.
Samples frames from a horizontal video clip, detects the dominant speaker/face
horizontal position, and returns a normalized X center (0.0..1.0) for FFmpeg cropping.
Gracefully falls back to None (center crop) if OpenCV is unavailable or no faces are found.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def detect_speaker_crop_x(
    video_path: Path,
    start: float = 0.0,
    duration: float = 10.0,
    sample_fps: float = 1.0,
) -> Optional[float]:
    """
    Sample frames across [start, start + duration] and return the median
    normalized horizontal face center (0.0 = left, 0.5 = center, 1.0 = right).
    Returns None if OpenCV is not installed or no faces are detected.
    """
    try:
        import cv2  # type: ignore
    except ImportError:
        logger.debug("opencv-python-headless not installed; falling back to center crop.")
        return None

    if not video_path or not Path(video_path).exists():
        return None

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return None

    try:
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        face_cascade = cv2.CascadeClassifier(cascade_path)
        if face_cascade.empty():
            return None

        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        width = float(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        if width <= 0 or total_frames <= 0:
            return None

        step_sec = max(0.5, 1.0 / max(0.1, sample_fps))
        max_samples = 12
        end_t = start + max(1.0, duration)
        sample_times = []
        t = start
        while t < end_t and len(sample_times) < max_samples:
            sample_times.append(t)
            t += step_sec

        x_centers: list[float] = []
        for ts in sample_times:
            frame_idx = min(max(0, int(ts * fps)), total_frames - 1)
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ok, frame = cap.read()
            if not ok or frame is None:
                continue

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.15,
                minNeighbors=5,
                minSize=(40, 40),
            )
            if len(faces) > 0:
                # Pick the largest detected face (dominant speaker)
                fx, fy, fw, fh = max(faces, key=lambda b: b[2] * b[3])
                center_x = (fx + fw / 2.0) / width
                x_centers.append(max(0.0, min(1.0, float(center_x))))

        if not x_centers:
            return None

        x_centers.sort()
        mid = len(x_centers) // 2
        if len(x_centers) % 2 == 1:
            return x_centers[mid]
        return (x_centers[mid - 1] + x_centers[mid]) / 2.0
    except Exception as exc:
        logger.warning("Face-tracking crop detection failed: %s", exc)
        return None
    finally:
        cap.release()
