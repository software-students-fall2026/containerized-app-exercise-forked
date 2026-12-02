"""Shared helpers for the landmark classifier: the CSV format and the features.

Each sample is one hand pose: MediaPipe's 21 landmarks, saved as raw pixel
coordinates so the features can be changed later without re-recording.
"""

import csv
from pathlib import Path

import numpy as np

DATA_PATH = Path(__file__).parent / "data" / "landmarks.csv"
CLASSIFIER_PATH = Path(__file__).parent / "models" / "landmark_classifier.joblib"
NUM_POINTS = 21
WRIST, MIDDLE_KNUCKLE = 0, 9
COLUMNS = ["letter", "person"] + [
    f"{axis}{i}" for i in range(NUM_POINTS) for axis in "xyz"
]


def hand_features(points):
    """Turn 21 (x, y, z) landmarks into a feature vector.

    Positions are measured from the wrist and divided by the wrist-to-middle-
    knuckle distance, so where the hand is and how big it looks don't matter.
    The hand is NOT rotated upright: orientation is what tells G/H from P.
    """
    pts = np.asarray(points, dtype=float).reshape((NUM_POINTS, 3))
    pts = pts - pts[WRIST]
    scale = np.linalg.norm(pts[MIDDLE_KNUCKLE, :2]) or 1.0
    return (pts / scale).ravel()


def mirror_features(features):
    """Flip features left-to-right, turning a right hand into a left hand.

    No ASL letter differs only by which hand signs it, so training on both
    versions lets left- and right-handed signers share data.
    """
    flipped = np.array(features, dtype=float).reshape((-1, NUM_POINTS, 3))
    flipped[..., 0] *= -1
    return flipped.reshape(np.shape(features))


def append_samples(rows, path=DATA_PATH):
    """Append (letter, person, points) samples to the CSV, adding a header if new."""
    path.parent.mkdir(exist_ok=True)
    is_new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        if is_new:
            writer.writerow(COLUMNS)
        for letter, person, points in rows:
            coords = [f"{value:.2f}" for point in points for value in point]
            writer.writerow([letter.upper(), person, *coords])


def load_samples(path=DATA_PATH):
    """Return (letters, people, points) arrays from the CSV."""
    with path.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    letters = np.array([row["letter"] for row in rows])
    people = np.array([row["person"] for row in rows])
    points = np.array(
        [[float(row[column]) for column in COLUMNS[2:]] for row in rows]
    ).reshape((-1, NUM_POINTS, 3))
    return letters, people, points
