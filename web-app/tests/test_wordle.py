"""Tests for the wordle page, score API and word list."""

import json
import re
from pathlib import Path

import pytest

WORDS_PATH = Path(__file__).parent.parent / "static" / "data" / "words.json"
SIGNABLE_5 = re.compile(r"^[A-IK-Y]{5}$")  # same rule as wordle.js: no J or Z


def test_wordle_page(client, mocker, login):
    """The wordle page loads when logged in."""
    login()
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


def test_score_starts_at_zero(client, login, mydb):
    """A new player has no wins or losses."""
    login()
    out = client.get("/api/wordle/score")
    assert out.status_code == 200
    assert out.get_json() == {"wins": 0, "losses": 0}
    assert mydb.wordle_scores.count_documents({}) == 0


def test_record_win(client, login, mydb):
    """Posting a win adds one win."""
    login()
    out = client.post("/api/wordle/score", json={"result": "win"})
    assert out.status_code == 200
    assert out.get_json() == {"wins": 1, "losses": 0}
    assert mydb.wordle_scores.find_one({"user_id": "u1"})["wins"] == 1


def test_record_loss(client, login, mydb):  # pylint: disable=unused-argument
    """Posting a loss adds one loss."""
    login()
    out = client.post("/api/wordle/score", json={"result": "loss"})
    assert out.get_json() == {"wins": 0, "losses": 1}


def test_scores_add_up(client, login, mydb):  # pylint: disable=unused-argument
    """Several games add up, and GET returns the totals."""
    login()
    for result in ["win", "loss", "win"]:
        client.post("/api/wordle/score", json={"result": result})
    out = client.get("/api/wordle/score")
    assert out.get_json() == {"wins": 2, "losses": 1}


def test_scores_are_per_user(client, login, mydb):
    """One player's score doesn't show up for another."""
    mydb.wordle_scores.insert_one({"user_id": "someone-else", "wins": 5})
    login()
    out = client.get("/api/wordle/score")
    assert out.get_json() == {"wins": 0, "losses": 0}


def test_wordle_separate_from_hangman(client, login, mydb):
    """Wordle results don't change the hangman score."""
    login()
    client.post("/api/wordle/score", json={"result": "win"})
    assert mydb.hangman_scores.count_documents({}) == 0
    out = client.get("/api/hangman/score")
    assert out.get_json() == {"wins": 0, "losses": 0}


@pytest.mark.parametrize("body", [{"result": "draw"}, {}, None])
def test_bad_result(client, login, mydb, body):
    """Anything other than win or loss is rejected and nothing is saved."""
    login()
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
