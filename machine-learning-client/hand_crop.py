"""Find the hand in a frame with MediaPipe, so models only see the hand.

MediaPipe is Google's open-source library for real-time, on-device
media processing, such as hand tracking.
"""

from pathlib import Path

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

MODEL_DIR = Path(__file__).parent / "models"
PADDING = 1.6


def load_landmarker():
    """Load MediaPipe's hand landmarker (call once, then reuse it)."""
    options = vision.HandLandmarkerOptions(
        base_options=BaseOptions(
            model_asset_path=str(MODEL_DIR / "hand_landmarker.task")
        ),
        num_hands=1,
    )
    return vision.HandLandmarker.create_from_options(options)


def detect_hand(landmarker, frame):
    """Return the hand's 21 landmarks as (x, y, z) in pixels, or None.

    x and y are pixel positions in the frame; z is depth relative to the
    wrist, on roughly the same scale as x.
    """
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    if not result.hand_landmarks:
        return None
    height, width = frame.shape[:2]
    return [
        (point.x * width, point.y * height, point.z * width)
        for point in result.hand_landmarks[0]
    ]


def hand_box(points, frame_shape):
    """Return a square (left, top, right, bottom) box around the landmarks."""
    height, width = frame_shape[:2]
    xs = [x for x, _, _ in points]
    ys = [y for _, y, _ in points]
    center_x, center_y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    half = max(max(xs) - min(xs), max(ys) - min(ys)) * PADDING / 2
    return (
        int(max(center_x - half, 0)),
        int(max(center_y - half, 0)),
        int(min(center_x + half, width)),
        int(min(center_y + half, height)),
    )


def find_hand_box(landmarker, frame):
    """Return a square (left, top, right, bottom) box around the hand, or None."""
    points = detect_hand(landmarker, frame)
    return None if points is None else hand_box(points, frame.shape)
