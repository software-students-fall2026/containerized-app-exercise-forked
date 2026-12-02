"""Predict ASL letters, and score the model on labeled snapshots letter by letter.

The hand is found with MediaPipe, then classified by the landmark classifier
(models/landmark_classifier.joblib, made by train.py). If that file doesn't
exist yet, the pre-trained YOLO model classifies a crop of the hand instead.

Put test images in one folder per letter, named after the letter:
    snapshots/A/*.jpg, snapshots/B/*.jpg, ...

Then run:
    pipenv run python evaluate.py              # default folder: snapshots/
    pipenv run python evaluate.py path/to/dir  # or another folder
    pipenv run python evaluate.py --yolo       # force YOLO, to compare

Each image is scored twice: as saved, and mirrored left-to-right, to show
whether the model prefers one orientation of the hand. "none" means no hand
or no confident letter. Don't score images that were also used for training.
"""

import argparse
import base64
import binascii
import threading
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, NamedTuple

import cv2
import joblib
import numpy as np
from ultralytics import YOLO

from hand_crop import detect_hand, hand_box, load_landmarker
from landmarks import CLASSIFIER_PATH, hand_features

MODEL_PATH = Path(__file__).parent / "models" / "asl_letters_yolo11n.pt"
DEFAULT_DIR = Path(__file__).parent / "snapshots"
CONFIDENCE = 0.25  # low on purpose, so weak but correct guesses still count
NO_DETECTION = "-"


class Models(NamedTuple):
    """The loaded models: a hand finder, plus a classifier or YOLO."""

    landmarker: Any
    classifier: Any = None  # landmark classifier, if trained
    yolo: Any = None  # fallback when there is no classifier


_MODELS = None
# Flask serves requests on several threads; the models are shared, so one at a time.
_LOCK = threading.Lock()


def load_models(use_classifier=True):
    """Load the hand landmarker and the classifier, or YOLO if there is none."""
    if use_classifier and CLASSIFIER_PATH.exists():
        return Models(load_landmarker(), classifier=joblib.load(CLASSIFIER_PATH))
    return Models(load_landmarker(), yolo=YOLO(str(MODEL_PATH)))


def _get_models():
    """Load the models on first use and reuse them afterwards."""
    global _MODELS  # pylint: disable=global-statement
    if _MODELS is None:
        _MODELS = load_models()
    return _MODELS


def top_prediction(model, image):
    """Return (letter, confidence) of the most confident box, or NO_DETECTION."""
    result = model(image, imgsz=512, conf=CONFIDENCE, device="cpu", verbose=False)[0]
    if len(result.boxes) == 0:
        return NO_DETECTION, 0.0
    best = max(result.boxes, key=lambda box: float(box.conf))
    return model.names[int(best.cls)], float(best.conf)


def predict_hand(models, image):
    """Find the hand and classify it. NO_DETECTION if no hand or no confident letter."""
    points = detect_hand(models.landmarker, image)
    if points is None:
        return NO_DETECTION, 0.0
    if models.classifier is None:
        left, top, right, bottom = hand_box(points, image.shape)
        return top_prediction(models.yolo, image[top:bottom, left:right])

    probs = models.classifier.predict_proba([hand_features(points)])[0]
    best = int(np.argmax(probs))
    if probs[best] < CONFIDENCE:
        return NO_DETECTION, 0.0
    return str(models.classifier.classes_[best]), float(probs[best])


def decode_frame(encoded):
    """Turn a base64 (optionally data-URL) string into a BGR image."""
    if not isinstance(encoded, str) or not encoded:
        raise ValueError("Invalid frame")
    if "," in encoded:
        encoded = encoded.split(",", 1)[1]
    try:
        raw = base64.b64decode(encoded)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Invalid base64 image") from exc

    image = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Frame is not a valid image")
    return image


def vote(predictions):
    """Pick the letter most frames agree on; break ties by total confidence.

    Returns (letter, mean confidence of that letter's frames), or ("", 0.0)
    when no frame found a letter.
    """
    confs = defaultdict(list)
    for letter, conf in predictions:
        if letter != NO_DETECTION:
            confs[letter].append(conf)
    if not confs:
        return "", 0.0
    winner = max(confs, key=lambda k: (len(confs[k]), sum(confs[k])))
    return winner, sum(confs[winner]) / len(confs[winner])


def predict_letter(frames):
    """Decode base64 frames, classify the hand in each, and vote on the letter.

    Frames are expected mirrored (selfie view), matching try_yolo.py and the
    snapshots/ test images.
    """
    images = [decode_frame(encoded) for encoded in frames]
    with _LOCK:
        models = _get_models()
        predictions = [predict_hand(models, image) for image in images]
    return vote(predictions)


def score_letter(models, letter_dir, mirror):
    """Return counts of what the model predicted for every image of one letter."""
    predictions = Counter()
    for path in sorted(letter_dir.glob("*.jpg")):
        image = cv2.imread(str(path))
        if image is None:
            continue
        if mirror:
            image = cv2.flip(image, 1)
        letter, _ = predict_hand(models, image)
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
    parser = argparse.ArgumentParser(description="Score the model on letter folders.")
    parser.add_argument("folder", nargs="?", default=DEFAULT_DIR, type=Path)
    parser.add_argument(
        "--yolo", action="store_true", help="use YOLO, not the classifier"
    )
    args = parser.parse_args()
    root = args.folder
    letter_dirs = sorted(d for d in root.iterdir() if d.is_dir() and len(d.name) == 1)
    if not letter_dirs:
        raise SystemExit(f"No letter folders (A, B, ...) found in {root}")

    models = load_models(use_classifier=not args.yolo)
    print("model:", "YOLO" if models.classifier is None else CLASSIFIER_PATH.name)
    totals = {False: Counter(), True: Counter()}
    print(f"{'letter':<8}{'as saved':<34}mirrored")
    for letter_dir in letter_dirs:
        letter = letter_dir.name.upper()
        row = []
        for mirror in (False, True):
            predictions = score_letter(models, letter_dir, mirror)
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
