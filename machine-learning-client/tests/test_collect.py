"""Tests for collect.py, with the webcam and MediaPipe faked."""

from collections import Counter

import cv2
import numpy as np
import pytest

import collect

POINTS = [(5.0, 5.0, 0.0)] * 21


def blank_frame():
    """A small black camera frame."""
    return np.zeros((60, 80, 3), dtype=np.uint8)


def test_existing_counts_no_file(mocker, tmp_path):
    """No data file yet means no samples."""
    mocker.patch("collect.DATA_PATH", tmp_path / "missing.csv")
    assert not collect.existing_counts("jack")


def test_existing_counts(mocker, tmp_path):
    """Only this person's samples are counted."""
    data_path = tmp_path / "landmarks.csv"
    data_path.write_text("", encoding="utf-8")
    mocker.patch("collect.DATA_PATH", data_path)
    letters = np.array(["A", "A", "B"])
    people = np.array(["jack", "mia", "jack"])
    mocker.patch("collect.load_samples", return_value=(letters, people, None))
    assert collect.existing_counts("jack") == Counter({"A": 1, "B": 1})


@pytest.mark.parametrize("points, saved", [(POINTS, "A"), (None, "")])
def test_draw_status(points, saved):
    """Drawing the overlay changes the frame, with or without a hand."""
    frame = blank_frame()
    collect.draw_status(frame, points, Counter({"A": 2}), saved)
    assert frame.any()


def test_read_mirrored(mocker):
    """Frames are flipped left-to-right; a failed read gives None."""
    frame = blank_frame()
    frame[:, 0] = 255  # white left edge
    camera = mocker.MagicMock()
    camera.read.side_effect = [(True, frame), (False, None)]
    assert collect.read_mirrored(camera)[:, -1].all()
    assert collect.read_mirrored(camera) is None


def test_record_webcam(mocker):
    """A letter key saves a sample; Esc stops recording."""
    camera = mocker.patch("collect.cv2.VideoCapture").return_value
    camera.isOpened.return_value = True
    camera.read.return_value = (True, blank_frame())
    mocker.patch("collect.load_landmarker")
    mocker.patch("collect.existing_counts", return_value=Counter())
    mocker.patch("collect.detect_hand", return_value=POINTS)
    mocker.patch("collect.cv2.waitKey", side_effect=[ord("a"), collect.ESC])
    mocker.patch("collect.cv2.imshow")
    mocker.patch("collect.cv2.destroyAllWindows")
    save = mocker.patch("collect.append_samples")

    collect.record_webcam("jack")
    save.assert_called_once_with([("A", "jack", POINTS)])
    camera.release.assert_called_once()


def test_record_webcam_no_camera(mocker):
    """A webcam that won't open stops with a message."""
    mocker.patch("collect.cv2.VideoCapture").return_value.isOpened.return_value = False
    with pytest.raises(SystemExit):
        collect.record_webcam("jack")


def test_import_folder(mocker, tmp_path, capsys):
    """Images with a hand are saved; the rest are counted as skipped."""
    folder = tmp_path / "B"
    folder.mkdir()
    for i in range(2):
        cv2.imwrite(str(folder / f"{i}.jpg"), blank_frame())
    (folder / "readme.txt").write_text("not an image", encoding="utf-8")
    mocker.patch("collect.load_landmarker")
    mocker.patch("collect.detect_hand", side_effect=[POINTS, None])
    save = mocker.patch("collect.append_samples")

    collect.import_folder("kaggle", tmp_path, limit=10)
    assert save.call_args.args[0] == [("B", "kaggle", POINTS)]
    assert "B: saved 1/2, no hand in 1" in capsys.readouterr().out


def test_import_folder_no_letters(tmp_path):
    """A folder without letter folders stops with a message."""
    with pytest.raises(SystemExit):
        collect.import_folder("kaggle", tmp_path, limit=10)


@pytest.mark.parametrize(
    "args, called",
    [
        (["--person", "jack"], "record_webcam"),
        (["--person", "k", "--from-dir", "x"], "import_folder"),
    ],
)
def test_main_picks_source(mocker, args, called):
    """main records from the webcam, or imports with --from-dir."""
    mocker.patch("sys.argv", ["collect.py", *args])
    webcam = mocker.patch("collect.record_webcam")
    folder = mocker.patch("collect.import_folder")
    collect.main()
    assert (webcam if called == "record_webcam" else folder).called
    assert not (folder if called == "record_webcam" else webcam).called
