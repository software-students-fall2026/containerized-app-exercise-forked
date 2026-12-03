"""Tests for hand_crop.py."""

import numpy as np

import hand_crop


def test_missing_hand(mocker):
    """Check None is returned when no hand is detected."""
    mocker.patch("hand_crop.mp.Image")

    tracker = mocker.MagicMock()
    tracker.detect.return_value = mocker.MagicMock(hand_landmarks=[])
    picture = np.zeros((100, 100, 3), dtype=np.uint8)
    assert hand_crop.find_hand_box(tracker, picture) is None


def test_found_hand(mocker):
    """Check the bounding box when hand is found."""
    mocker.patch("hand_crop.mp.Image")
    
    spot1 = mocker.MagicMock(x=0.2, y=0.2)
    spot2 = mocker.MagicMock(x=0.6, y=0.6)
    tracker = mocker.MagicMock()
    tracker.detect.return_value = mocker.MagicMock(hand_landmarks=[[spot1, spot2]])
    picture = np.zeros((100, 100, 3), dtype=np.uint8)

    result = hand_crop.find_hand_box(tracker, picture)
    assert result is not None
    assert len(result) == 4
