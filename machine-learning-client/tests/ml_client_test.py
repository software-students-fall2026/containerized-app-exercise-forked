"""Tests for the ml client."""

import base64

import cv2
import mongomock
import numpy as np
import pytest

import client as ml_client
import db
import evaluate
import hand_crop


@pytest.fixture
def app():
    """Set up test app."""
    ml_client.app.config["TESTING"] = True
    return ml_client.app


def make_fake_pic():
    """Make a dummy jpg as base64."""
    blank = np.zeros((10, 10, 3), dtype=np.uint8)
    _, buffer = cv2.imencode(".jpg", blank)
    return base64.b64encode(buffer.tobytes()).decode("ascii")


def test_health_stuff(client):
    """Check health route."""
    reply = client.get("/health")
    assert reply.status_code == 200
    assert reply.get_json() == {"status": "ok"}


def test_predict_missing(client):
    """Check that empty/missing frames return 400."""
    first = client.post("/predict", json={})
    second = client.post("/predict", json={"frames": []})
    assert first.status_code == 400
    assert second.status_code == 400


def test_predict_good(client, mocker):
    """Check that valid prediction gets saved."""
    temp_db = mongomock.MongoClient().db
    mocker.patch("client.get_db", return_value=temp_db)
    mocker.patch("client.predict_letter", return_value=("A", 0.91))

    reply = client.post("/predict", json={"frames": ["abc"], "user_id": "u1"})
    assert reply.status_code == 200
    assert reply.get_json()["letter"] == "A"
    assert temp_db.predictions.count_documents({"user_id": "u1"}) == 1


def test_predict_nothing(client, mocker):
    """Check that nothing is saved if no letter found."""
    temp_db = mongomock.MongoClient().db
    mocker.patch("client.get_db", return_value=temp_db)
    mocker.patch("client.predict_letter", return_value=("", 0.0))

    reply = client.post("/predict", json={"frames": ["abc"]})
    assert reply.status_code == 200
    assert temp_db.predictions.count_documents({}) == 0


def test_predict_crash(client, mocker):
    """Check that value error gives 400."""
    mocker.patch("client.predict_letter", side_effect=ValueError("bad img"))
    reply = client.post("/predict", json={"frames": ["abc"]})
    assert reply.status_code == 400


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
        evaluate.predict_letter(["not-valid-base64!!!"])

    garbage = base64.b64encode(b"hello world").decode("ascii")
    with pytest.raises(ValueError):
        evaluate.predict_letter([garbage])


def test_summary_text():
    """Check describe output."""
    stuff = {"A": 3, "B": 1, evaluate.NO_DETECTION: 1}
    words = evaluate.describe(stuff, "A")
    assert "3/5 (60%)" in words
    assert "B: 1" in words


def test_database(mocker):
    """Check db helper."""
    db.get_client.cache_clear()
    fake_mongo = mongomock.MongoClient()
    mocker.patch("db.MongoClient", return_value=fake_mongo)

    assert db.get_db() is not None
    db.get_client.cache_clear()


def test_missing_hand(mocker):
    """Check None is returned when no hand is detected."""
    tracker = mocker.MagicMock()
    tracker.detect.return_value = mocker.MagicMock(hand_landmarks=[])
    picture = np.zeros((100, 100, 3), dtype=np.uint8)
    assert hand_crop.find_hand_box(tracker, picture) is None


def test_found_hand(mocker):
    """Check the bounding box when hand is found."""
    spot1 = mocker.MagicMock(x=0.2, y=0.2)
    spot2 = mocker.MagicMock(x=0.6, y=0.6)
    tracker = mocker.MagicMock()
    tracker.detect.return_value = mocker.MagicMock(hand_landmarks=[[spot1, spot2]])
    picture = np.zeros((100, 100, 3), dtype=np.uint8)

    result = hand_crop.find_hand_box(tracker, picture)
    assert result is not None
    assert len(result) == 4
