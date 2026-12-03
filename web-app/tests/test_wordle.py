"""Tests for the wordle page, score API and word list."""

import json
import re
from pathlib import Path

import mongomock
import pytest

from app import app as flask_app

WORDS_PATH = Path(__file__).parent.parent / "static" / "data" / "words.json"
SIGNABLE_5 = re.compile(r"^[A-IK-Y]{5}$")  # same rule as wordle.js: no J or Z


@pytest.fixture
def app():
    """Set up test app."""
    flask_app.config["TESTING"] = True
    return flask_app


@pytest.fixture(name="mydb")
def fixture_mydb(mocker):
    """Swap the real database for an in-memory one."""
    db = mongomock.MongoClient().db
    mocker.patch("app.get_db", return_value=db)
    return db


def fake_login(client, mocker, user_id="u1"):
    """Log in a dummy user for protected routes."""
    usr = mocker.MagicMock()
    usr.id = user_id
    usr.is_authenticated = True
    usr.is_active = True
    usr.is_anonymous = False
    usr.get_id.return_value = user_id
    mocker.patch("app.get_user_by_id", return_value=usr)
    with client.session_transaction() as sess:
        sess["_user_id"] = user_id
    return usr


def test_wordle_page(client, mocker):
    """The wordle page loads when logged in."""
    fake_login(client, mocker)
    mocker.patch("app.render_template", return_value="ok")
    out = client.get("/wordle")
    assert out.status_code == 200


@pytest.mark.parametrize(
    "method, url",
    [
        ("get", "/wordle"),
        ("get", "/api/wordle/score"),
        ("post", "/api/wordle/score"),
    ],
)
def test_wordle_needs_login(client, method, url):
    """Every wordle route redirects when logged out."""
    out = getattr(client, method)(url)
    assert out.status_code == 302


def test_score_starts_at_zero(client, mocker, mydb):
    """A new player has no wins or losses."""
    fake_login(client, mocker)
    out = client.get("/api/wordle/score")
    assert out.status_code == 200
    assert out.get_json() == {"wins": 0, "losses": 0}
    assert mydb.wordle_scores.count_documents({}) == 0


def test_record_win(client, mocker, mydb):
    """Posting a win adds one win."""
    fake_login(client, mocker)
    out = client.post("/api/wordle/score", json={"result": "win"})
    assert out.status_code == 200
    assert out.get_json() == {"wins": 1, "losses": 0}
    assert mydb.wordle_scores.find_one({"user_id": "u1"})["wins"] == 1


def test_record_loss(client, mocker, mydb):  # pylint: disable=unused-argument
    """Posting a loss adds one loss."""
    fake_login(client, mocker)
    out = client.post("/api/wordle/score", json={"result": "loss"})
    assert out.get_json() == {"wins": 0, "losses": 1}


def test_scores_add_up(client, mocker, mydb):  # pylint: disable=unused-argument
    """Several games add up, and GET returns the totals."""
    fake_login(client, mocker)
    for result in ["win", "loss", "win"]:
        client.post("/api/wordle/score", json={"result": result})
    out = client.get("/api/wordle/score")
    assert out.get_json() == {"wins": 2, "losses": 1}


def test_scores_are_per_user(client, mocker, mydb):
    """One player's score doesn't show up for another."""
    mydb.wordle_scores.insert_one({"user_id": "someone-else", "wins": 5})
    fake_login(client, mocker)
    out = client.get("/api/wordle/score")
    assert out.get_json() == {"wins": 0, "losses": 0}


def test_wordle_separate_from_hangman(client, mocker, mydb):
    """Wordle results don't change the hangman score."""
    fake_login(client, mocker)
    client.post("/api/wordle/score", json={"result": "win"})
    assert mydb.hangman_scores.count_documents({}) == 0
    out = client.get("/api/hangman/score")
    assert out.get_json() == {"wins": 0, "losses": 0}


@pytest.mark.parametrize("body", [{"result": "draw"}, {}, None])
def test_bad_result(client, mocker, mydb, body):
    """Anything other than win or loss is rejected and nothing is saved."""
    fake_login(client, mocker)
    out = client.post("/api/wordle/score", json=body)
    assert out.status_code == 400
    assert "error" in out.get_json()
    assert mydb.wordle_scores.count_documents({}) == 0


def test_word_list_has_wordle_words():
    """words.json has enough 5-letter words that can be signed (no J or Z)."""
    data = json.loads(WORDS_PATH.read_text(encoding="utf-8"))
    words = {w.upper() for group in data.values() for w in group}
    playable = [w for w in words if SIGNABLE_5.match(w)]
    assert len(playable) >= 10