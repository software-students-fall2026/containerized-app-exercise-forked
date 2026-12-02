"""Tests for the ml client routes."""

import mongomock
import pytest

import client as ml_client


@pytest.fixture
def app():
    """Set up test app."""
    ml_client.app.config["TESTING"] = True
    return ml_client.app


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
