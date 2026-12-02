"""Record hand-landmark samples for training the letter classifier.

From the webcam (run natively, not in Docker, which can't reach the camera):
    pipenv run python collect.py --person jack

    Hold a sign and press its letter key to save a sample; hold the key down
    to save several (at most 10 a second). Move your hand a little between
    samples. Press Esc to quit.

From folders of labeled images, one folder per letter (A/, B/, ...), such as
snapshots/ or a downloaded ASL alphabet dataset (--limit images per letter,
picked at random):
    pipenv run python collect.py --person kaggle --from-dir path/to/letters

    The Kaggle ASL Alphabet dataset (grassknoted/asl-alphabet) downloads with:
    pipenv run python -c "import kagglehub; \
print(kagglehub.dataset_download('grassknoted/asl-alphabet'))"
    Its letter folders are in asl_alphabet_train/asl_alphabet_train/.

Samples are appended to data/landmarks.csv. Use a different --person for each
signer, so train.py can test on someone the model hasn't seen.
"""

import argparse
import random
import time
from collections import Counter
from pathlib import Path

import cv2

from hand_crop import detect_hand, load_landmarker
from landmarks import DATA_PATH, append_samples, load_samples

IMAGE_TYPES = {".jpg", ".jpeg", ".png"}
SAVE_GAP_S = 0.1
ESC = 27
GREEN = (0, 200, 0)
WHITE = (255, 255, 255)


def existing_counts(person):
    """Count this person's saved samples per letter."""
    if not DATA_PATH.exists():
        return Counter()
    letters, people, _ = load_samples()
    return Counter(letters[people == person])


def draw_status(frame, points, counts, last_saved):
    """Draw the landmarks and how many samples each letter has."""
    for x, y, _ in points or []:
        cv2.circle(frame, (int(x), int(y)), 4, GREEN, -1)
    if points is None:
        cv2.putText(frame, "no hand", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, WHITE, 2)
    if last_saved:
        cv2.putText(
            frame,
            f"saved {last_saved}",
            (10, 65),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            GREEN,
            2,
        )
    summary = " ".join(f"{k}:{v}" for k, v in sorted(counts.items()))
    cv2.putText(
        frame,
        summary,
        (10, frame.shape[0] - 15),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        WHITE,
        1,
    )


def read_mirrored(camera):
    """Return the next webcam frame mirrored (selfie view, as the web app sends)."""
    ok, frame = camera.read()
    return cv2.flip(frame, 1) if ok else None


def record_webcam(person):
    """Save a sample each time a letter key is pressed while a hand is visible."""
    camera = cv2.VideoCapture(0)
    if not camera.isOpened():
        raise SystemExit(
            "Could not open the webcam. Allow camera access for your terminal or VS Code."
        )
    landmarker = load_landmarker()
    counts = existing_counts(person)
    last_saved, last_time = "", 0.0

    while (frame := read_mirrored(camera)) is not None:
        points = detect_hand(landmarker, frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ESC:
            break
        letter = chr(key).upper() if key < 128 and chr(key).isalpha() else ""
        now = time.monotonic()
        if letter and points is not None and now - last_time >= SAVE_GAP_S:
            append_samples([(letter, person, points)])
            counts[letter] += 1
            last_saved, last_time = letter, now

        draw_status(frame, points, counts, last_saved)
        cv2.imshow("Record ASL samples (letter key = save, Esc = quit)", frame)

    camera.release()
    landmarker.close()
    cv2.destroyAllWindows()


def import_folder(person, root, limit):
    """Save landmarks from every image in root/<letter>/ where a hand is found."""
    letter_dirs = sorted(
        d for d in Path(root).iterdir() if d.is_dir() and len(d.name) == 1
    )
    if not letter_dirs:
        raise SystemExit(f"No letter folders (A, B, ...) found in {root}")
    landmarker = load_landmarker()

    for letter_dir in letter_dirs:
        images = sorted(
            p for p in letter_dir.iterdir() if p.suffix.lower() in IMAGE_TYPES
        )
        # Datasets are often video frames in order: sample across all of them
        # (with a fixed seed, so reruns pick the same images).
        images = random.Random(0).sample(images, min(limit, len(images)))
        rows, tried = [], 0
        for path in images:
            tried += 1
            image = cv2.imread(str(path))
            points = None if image is None else detect_hand(landmarker, image)
            if points is not None:
                rows.append((letter_dir.name, person, points))
        append_samples(rows)
        skipped = f", no hand in {tried - len(rows)}" if tried > len(rows) else ""
        print(f"{letter_dir.name.upper()}: saved {len(rows)}/{tried}{skipped}")
    landmarker.close()


def main():
    """Parse arguments and record from the webcam or a folder."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--person", required=True, help="who is signing, e.g. jack")
    parser.add_argument("--from-dir", help="import images from letter folders instead")
    parser.add_argument(
        "--limit", type=int, default=300, help="max images per letter with --from-dir"
    )
    args = parser.parse_args()
    if args.from_dir:
        import_folder(args.person, args.from_dir, args.limit)
    else:
        record_webcam(args.person)


if __name__ == "__main__":
    main()
