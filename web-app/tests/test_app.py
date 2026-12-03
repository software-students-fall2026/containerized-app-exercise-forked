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


def fake_login(client, mocker):
    """Log in a dummy user for protected routes."""
    usr = mocker.MagicMock()
    usr.id = "u1"
    usr.is_authenticated = True
    usr.is_active = True
    usr.is_anonymous = False
    usr.get_id.return_value = "u1"

    mocker.patch("app.get_user_by_id", return_value=usr)
    with client.session_transaction() as sess:
        sess["_user_id"] = "u1"
    return usr


def test_index(client, mocker):
    """Test home page loads when logged in."""
    fake_login(client, mocker)
    mocker.patch("app.render_template", return_value="ok")
    out = client.get("/")
    assert out.status_code == 200


def test_index_redirect(client):
    """Test home page redirects when logged out."""
    out = client.get("/")
    assert out.status_code == 302


def test_hangman_page(client, mocker):
    """Test hangman page loads when logged in."""
    fake_login(client, mocker)
    mocker.patch("app.render_template", return_value="ok")
    out = client.get("/hangman")
    assert out.status_code == 200


def test_hangman_redirect(client):
    """Test hangman page redirects when logged out."""
    out = client.get("/hangman")
    assert out.status_code == 302


def test_frame_ok(client, mocker):
    """Test sending a frame to ML client."""
    fake_login(client, mocker)
    dummy = mocker.MagicMock()
    dummy.ok = True
    dummy.status_code = 200
    dummy.json.return_value = {"letter": "A", "confidence": 0.9}

    mydb = mocker.MagicMock()

    post = mocker.patch("app.requests.post", return_value=dummy)
    mocker.patch("app.get_db", return_value=mydb)
    adder = mocker.patch("app.add_letter_to_bottle")

    out = client.post(
        "/api/frame",
        data={
            "frame": [
                (io.BytesIO(b"123"), "test0.jpg"),
                (io.BytesIO(b"456"), "test1.jpg"),
            ]
        },
        content_type="multipart/form-data",
    )

    assert out.status_code == 200
    assert out.get_json()["letter"] == "A"
    # every frame in the burst is forwarded, for the ML client to vote on
    assert len(post.call_args.kwargs["json"]["frames"]) == 2
    # the ML client saves predictions itself, so the web app must not
    assert not mydb.predictions.insert_one.called
    adder.assert_called_once_with("A", "u1")


def test_frame_fail(client, mocker):
    """Test when ML client returns an error."""
    fake_login(client, mocker)
    dummy = mocker.MagicMock()
    dummy.ok = False
    dummy.status_code = 500
    dummy.json.return_value = {"error": "bad frame"}

    mocker.patch("app.requests.post", return_value=dummy)

    out = client.post(
        "/api/frame",
        data={"frame": (io.BytesIO(b"123"), "test.jpg")},
        content_type="multipart/form-data",
    )

    assert out.status_code == 500


def test_get_predictions(client, mocker):
    """Test getting predictions from db."""
    fake_login(client, mocker)
    mydb = mongomock.MongoClient().db
    mydb.predictions.insert_many(
        [
            {"user_id": "u1", "letter": "A", "confidence": 0.9, "created_at": 1},
            {"user_id": "u1", "letter": "C", "confidence": 0.8, "created_at": 2},
            {"user_id": "u2", "letter": "Z", "confidence": 0.5, "created_at": 3},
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
    fake_login(client, mocker)
    seeder = mocker.patch("app.seed")
    out = client.post("/api/seed")

    assert out.status_code == 200
    assert out.get_json() == {"status": "seeded"}
    seeder.assert_called_once_with(user_id="u1")


def test_delete_predictions(client, mocker):
    """Test clearing predictions."""
    fake_login(client, mocker)
    mydb = mongomock.MongoClient().db
    mydb.predictions.insert_many(
        [{"user_id": "u1", "letter": "A"}, {"user_id": "u1", "letter": "B"}]
    )
    mocker.patch("app.get_db", return_value=mydb)

    out = client.delete("/api/predictions")
    assert out.status_code == 200
    assert out.get_json() == {"deleted": 2}
    assert mydb.predictions.count_documents({}) == 0


def test_stats(client, mocker):
    """Test letter stats endpoint."""
    fake_login(client, mocker)
    mydb = mongomock.MongoClient().db
    mydb.predictions.insert_many(
        [
            {"user_id": "u1", "letter": "A"},
            {"user_id": "u1", "letter": "A"},
            {"user_id": "u1", "letter": "B"},
        ]
    )
    mocker.patch("app.get_db", return_value=mydb)

    out = client.get("/api/stats/letters")
    assert out.status_code == 200
    assert out.get_json() == [
        {"letter": "A", "count": 2},
        {"letter": "B", "count": 1},
    ]


def test_register_and_login(client, mocker):
    """Test register and login routes."""
    mocker.patch("app.render_template", return_value="form")
    assert client.get("/register").status_code == 200
    assert client.get("/login").status_code == 200

    # missing fields on register
    out = client.post("/register", data={"username": "", "password": ""})
    assert out.status_code == 200

    # bad login
    mocker.patch("app.get_user_by_username", return_value=None)
    out = client.post("/login", data={"username": "bob", "password": "wrong"})
    assert out.status_code == 200

    # good register
    usr = mocker.MagicMock()
    usr.id = "u1"
    usr.is_active = True
    usr.get_id.return_value = "u1"
    mocker.patch("app.create_user", return_value=usr)
    out = client.post("/register", data={"username": "bob", "password": "123"})
    assert out.status_code == 302


def test_bottles_redirect(client):
    """Test bottles page redirects when logged out."""
    out = client.get("/bottles")
    assert out.status_code == 302


def test_bottles_page(client, mocker):
    """Test bottles page shows newest bottles first."""
    fake_login(client, mocker)
    mydb = mongomock.MongoClient().db
    mydb.bottles.insert_many(
        [
            {"letters": "AB", "created_at": 1},
            {"letters": "CD", "created_at": 2},
        ]
    )
    mocker.patch("app.get_db", return_value=mydb)
    render = mocker.patch("app.render_template", return_value="ok")

    out = client.get("/bottles")

    assert out.status_code == 200
    assert render.call_args.args[0] == "bottles.html"
    bottles = render.call_args.kwargs["bottles"]
    assert [b["letters"] for b in bottles] == ["CD", "AB"]


def test_logout(client, mocker):
    """Test logging out."""
    fake_login(client, mocker)
    out = client.post("/logout")
    assert out.status_code == 302
