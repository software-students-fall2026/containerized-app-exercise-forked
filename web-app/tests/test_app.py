"""Tests for the flask web app."""

import io

import mongomock
import pytest

from app import app as flask_app


@pytest.fixture
def app():
    """Set up test app."""
    flask_app.config["TESTING"] = True
    return flask_app


def test_index(client, mocker):
    """Test the homepage loads."""
    mocker.patch("app.render_template", return_value="ok")
    out = client.get("/")
    assert out.status_code == 200


def test_bottles(client, mocker):
    """Test the bottles page."""
    mydb = mongomock.MongoClient().db
    mydb.bottles.insert_one({"letters": ["A", "B"], "created_at": 1})

    mocker.patch("app.get_db", return_value=mydb)
    mocker.patch("app.render_template", return_value="bottles")

    out = client.get("/bottles")
    assert out.status_code == 200
    assert b"bottles" in out.data


def test_frame_ok(client, mocker):
    """Test sending a frame to ML client."""
    dummy = mocker.MagicMock()
    dummy.ok = True
    dummy.json.return_value = {"letter": "A", "confidence": 0.9}

    mocker.patch("app.requests.post", return_value=dummy)
    adder = mocker.patch("app.add_letter_to_bottle")

    out = client.post(
        "/api/frame",
        data={"frame": (io.BytesIO(b"123"), "test.jpg")},
        content_type="multipart/form-data",
    )

    assert out.status_code == 200
    assert out.get_json()["letter"] == "A"
    adder.assert_called_once_with("A")


def test_frame_fail(client, mocker):
    """Test when ML client returns an error."""
    dummy = mocker.MagicMock()
    dummy.ok = False
    dummy.status_code = 500
    dummy.json.return_value = {"error": "bad frame"}

    mocker.patch("app.requests.post", return_value=dummy)
    adder = mocker.patch("app.add_letter_to_bottle")

    out = client.post(
        "/api/frame",
        data={"frame": (io.BytesIO(b"123"), "test.jpg")},
        content_type="multipart/form-data",
    )

    assert out.status_code == 500
    assert not adder.called


def test_get_predictions(client, mocker):
    """Test getting predictions from db."""
    mydb = mongomock.MongoClient().db
    mydb.predictions.insert_many(
        [
            {"letter": "A", "confidence": 0.9, "created_at": 1},
            {"letter": "C", "confidence": 0.8, "created_at": 2},
        ]
    )
    mocker.patch("app.get_db", return_value=mydb)

    out = client.get("/api/predictions")
    stuff = out.get_json()

    assert out.status_code == 200
    assert len(stuff) == 2
    assert stuff[0]["letter"] == "C"
    assert stuff[1]["letter"] == "A"


def test_seed(client, mocker):
    """Test seed endpoint."""
    seeder = mocker.patch("app.seed")
    out = client.post("/api/seed")

    assert out.status_code == 200
    assert out.get_json() == {"status": "seeded"}
    assert seeder.called


def test_delete_predictions(client, mocker):
    """Test clearing predictions."""
    mydb = mongomock.MongoClient().db
    mydb.predictions.insert_many([{"letter": "A"}, {"letter": "B"}])
    mocker.patch("app.get_db", return_value=mydb)

    out = client.delete("/api/predictions")
    assert out.status_code == 200
    assert out.get_json() == {"deleted": 2}
    assert mydb.predictions.count_documents({}) == 0


def test_stats(client, mocker):
    """Test letter stats endpoint."""
    mydb = mongomock.MongoClient().db
    mydb.predictions.insert_many([{"letter": "A"}, {"letter": "A"}, {"letter": "B"}])
    mocker.patch("app.get_db", return_value=mydb)

    out = client.get("/api/stats/letters")
    assert out.status_code == 200
    assert out.get_json() == [
        {"letter": "A", "count": 2},
        {"letter": "B", "count": 1},
    ]
