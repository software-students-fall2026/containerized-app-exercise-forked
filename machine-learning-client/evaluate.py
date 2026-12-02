"""Score the YOLO ASL model on labeled snapshots, letter by letter.

Put test images in one folder per letter, named after the letter:
    snapshots/A/*.jpg, snapshots/B/*.jpg, ...

Then run:
    pipenv run python evaluate.py              # default folder: snapshots/
    pipenv run python evaluate.py path/to/dir  # or another folder

Each image is scored twice: as saved, and mirrored left-to-right, to show
whether the model prefers one orientation of the hand.
"""

import base64
import binascii
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

MODEL_PATH = Path(__file__).parent / "models" / "asl_letters_yolo11n.pt"
DEFAULT_DIR = Path(__file__).parent / "snapshots"
CONFIDENCE = 0.25  # low on purpose, so weak but correct guesses still count
NO_DETECTION = "-"

_MODEL = None


def _get_model():
    """Load and cache the YOLO model once."""
    global _MODEL  # pylint: disable=global-statement
    if _MODEL is None:
        _MODEL = YOLO(str(MODEL_PATH))
    return _MODEL


def top_prediction(model, image):
    """Return (letter, confidence) of the most confident box, or NO_DETECTION."""
    result = model(image, imgsz=512, conf=CONFIDENCE, device="cpu", verbose=False)[0]
    if len(result.boxes) == 0:
        return NO_DETECTION, 0.0
    best = max(result.boxes, key=lambda box: float(box.conf))
    return model.names[int(best.cls)], float(best.conf)


def predict_letter(frames):
    """Decode base64 frames and return (letter, confidence) using YOLO."""
    model = _get_model()
    best_letter = NO_DETECTION
    best_conf = 0.0

    for encoded in frames:
        if not isinstance(encoded, str) or not encoded:
            raise ValueError("Invalid frame")
        if "," in encoded:
            encoded = encoded.split(",", 1)[1]
        try:
            raw = base64.b64decode(encoded)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("Invalid base64 image") from exc

        arr = np.frombuffer(raw, dtype=np.uint8)
        image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError("Frame is not a valid image")

        letter, conf = top_prediction(model, image)
        if letter != NO_DETECTION and conf >= best_conf:
            best_letter, best_conf = letter, conf

    if best_letter == NO_DETECTION:
        return "", 0.0
    return best_letter, best_conf


def score_letter(model, letter_dir, mirror):
    """Return counts of what the model predicted for every image of one letter."""
    predictions = Counter()
    for path in sorted(letter_dir.glob("*.jpg")):
        image = cv2.imread(str(path))
        if image is None:
            continue
        if mirror:
            image = cv2.flip(image, 1)
        letter, _ = top_prediction(model, image)
        predictions[letter] += 1
    return predictions


def describe(predictions, letter):
    """Format a letter's results as 'correct/total (pct)  details'."""
    total = sum(predictions.values())
    correct = predictions[letter]
    wrong = {k: v for k, v in predictions.items() if k != letter}
    details = ", ".join(
        f"{'none' if k == NO_DETECTION else k}: {v}" for k, v in sorted(wrong.items())
    )
    return f"{correct}/{total} ({correct / total:.0%})".ljust(12) + details


def main():
    """Print per-letter and overall accuracy, as saved and mirrored."""
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DIR
    letter_dirs = sorted(d for d in root.iterdir() if d.is_dir() and len(d.name) == 1)
    if not letter_dirs:
        raise SystemExit(f"No letter folders (A, B, ...) found in {root}")

    model = YOLO(str(MODEL_PATH))
    totals = {False: Counter(), True: Counter()}
    print(f"{'letter':<8}{'as saved':<34}mirrored")
    for letter_dir in letter_dirs:
        letter = letter_dir.name.upper()
        row = []
        for mirror in (False, True):
            predictions = score_letter(model, letter_dir, mirror)
            if not predictions:
                continue
            totals[mirror]["correct"] += predictions[letter]
            totals[mirror]["total"] += sum(predictions.values())
            row.append(describe(predictions, letter))
        if row:
            print(f"{letter:<8}{row[0]:<34}{row[1]}")

    for mirror, label in ((False, "as saved"), (True, "mirrored")):
        correct, total = totals[mirror]["correct"], totals[mirror]["total"]
        print(f"overall {label}: {correct}/{total} ({correct / total:.0%})")


if __name__ == "__main__":
    main()
