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


def fake_models(mocker, probs):
    """Make models whose classifier returns the given letter probabilities."""
    classifier = mocker.MagicMock()
    classifier.classes_ = np.array(["A", "B"])
    classifier.predict_proba.return_value = np.array([probs])
    return evaluate.Models(mocker.MagicMock(), classifier)


def test_hand_nothing(mocker):
    """Check that no hand in the picture returns no detection."""
    mocker.patch("evaluate.detect_hand", return_value=None)

    guess, score = evaluate.predict_hand(
        fake_models(mocker, [0.1, 0.9]), np.zeros((10, 10, 3))
    )
    assert guess == evaluate.NO_DETECTION
    assert score == 0.0


def test_hand_winner(mocker):
    """Check that the most likely letter wins."""
    mocker.patch("evaluate.detect_hand", return_value=[(0.0, 0.0, 0.0)] * 21)

    guess, score = evaluate.predict_hand(
        fake_models(mocker, [0.1, 0.9]), np.zeros((10, 10, 3))
    )
    assert guess == "B"
    assert score == 0.9


def test_hand_unsure(mocker):
    """Check that a guess below the confidence cutoff returns no detection."""
    mocker.patch("evaluate.detect_hand", return_value=[(0.0, 0.0, 0.0)] * 21)

    guess, _ = evaluate.predict_hand(
        fake_models(mocker, [0.2, 0.2]), np.zeros((10, 10, 3))
    )
    assert guess == evaluate.NO_DETECTION


def test_letter_guess(mocker):
    """Check that predict_letter picks best frame."""
    mocker.patch("evaluate._get_models", return_value=mocker.MagicMock())
    predict = mocker.patch(
        "evaluate.predict_hand", side_effect=[("A", 0.5), ("B", 0.85)]
    )

    pic1 = make_fake_pic()
    pic2 = f"data:image/jpeg;base64,{pic1}"

    guess, score = evaluate.predict_letter([pic1, pic2])

    assert guess == "B"
    assert score == pytest.approx(0.85)
    assert predict.call_count == 2


def test_bad_pics(mocker):
    """Check that bad frames raise ValueError."""
    mocker.patch("evaluate._get_models", return_value=mocker.MagicMock())
    get_models = mocker.patch("evaluate._get_models")

    with pytest.raises(ValueError):
        evaluate.predict_letter([""])

    with pytest.raises(ValueError):
        evaluate.predict_letter(["not-valid-base64"])

    garbage = base64.b64encode(b"hello world").decode("ascii")
    with pytest.raises(ValueError):
        evaluate.predict_letter([garbage])

    get_models.assert_not_called()


def test_summary_text():
    """Check describe output."""
    stuff = {"A": 3, "B": 1, evaluate.NO_DETECTION: 1}
    words = evaluate.describe(stuff, "A")
    assert "3/5 (60%)" in words
    assert "B: 1" in words


def test_majority_vote(mocker):
    """Choose the most frequent letter across frames."""
    mocker.patch("evaluate._get_models", return_value=mocker.MagicMock())
    mocker.patch(
        "evaluate.predict_hand",
        side_effect=[("A", 0.5), ("A", 0.7), ("B", 0.95)],
    )

    pic = make_fake_pic()
    guess, score = evaluate.predict_letter([pic, pic, pic])

    assert guess == "A"
    assert score == pytest.approx(0.6)
