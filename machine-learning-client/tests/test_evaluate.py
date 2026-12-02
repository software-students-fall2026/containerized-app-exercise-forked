"""Tests for evaluate.py."""

import base64

import cv2
import numpy as np
import pytest

import evaluate


def make_fake_pic():
    """Make a dummy jpg as base64."""
    blank = np.zeros((10, 10, 3), dtype=np.uint8)
    _, buffer = cv2.imencode(".jpg", blank)
    return base64.b64encode(buffer.tobytes()).decode("ascii")


def test_top_nothing(mocker):
    """Check that empty boxes returns no detections."""
    output = mocker.MagicMock()
    output.boxes = []
    dummy = mocker.MagicMock(return_value=[output])

    guess, score = evaluate.top_prediction(dummy, np.zeros((10, 10, 3)))
    assert guess == evaluate.NO_DETECTION
    assert score == 0.0


def test_top_winner(mocker):
    """Check that highest confidence box wins."""
    item1 = mocker.MagicMock(conf=0.4)
    item1.cls = 0
    item2 = mocker.MagicMock(conf=0.9)
    item2.cls = 1

    output = mocker.MagicMock(boxes=[item1, item2])
    dummy = mocker.MagicMock(return_value=[output])
    dummy.names = {0: "A", 1: "B"}

    guess, score = evaluate.top_prediction(dummy, np.zeros((10, 10, 3)))
    assert guess == "B"
    assert score == 0.9


def test_letter_guess(mocker):
    """Check that predict_letter picks best frame."""
    mocker.patch("evaluate._get_model", return_value=mocker.MagicMock())
    mocker.patch("evaluate.top_prediction", side_effect=[("A", 0.5), ("B", 0.85)])

    pic1 = make_fake_pic()
    pic2 = f"data:image/jpeg;base64,{pic1}"
    guess, score = evaluate.predict_letter([pic1, pic2])
    assert guess == "B"
    assert score == 0.85


def test_bad_pics(mocker):
    """Check that bad frames raise ValueError."""
    mocker.patch("evaluate._get_model", return_value=mocker.MagicMock())

    with pytest.raises(ValueError):
        evaluate.predict_letter([""])

    with pytest.raises(ValueError):
        evaluate.predict_letter(["not-valid-base64"])

    garbage = base64.b64encode(b"hello world").decode("ascii")
    with pytest.raises(ValueError):
        evaluate.predict_letter([garbage])


def test_summary_text():
    """Check describe output."""
    stuff = {"A": 3, "B": 1, evaluate.NO_DETECTION: 1}
    words = evaluate.describe(stuff, "A")
    assert "3/5 (60%)" in words
    assert "B: 1" in words
