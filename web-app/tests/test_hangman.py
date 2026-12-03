"""Tests for the hangman page, score API and word list."""

import json
from pathlib import Path

import pytest

WORDS_PATH = Path(__file__).parent.parent / "static" / "data" / "words.json"


def test_score_starts_at_zero(client, login, mydb):
    """A new player has no wins or losses."""
    login()
    out = client.get("/api/hangman/score")
    assert out.status_code == 200
    assert out.get_json() == {"wins": 0, "losses": 0}
    assert mydb.hangman_scores.count_documents({}) == 0


def test_record_win(client, login, mydb):
    """Posting a win adds one win."""
    login()
    out = client.post("/api/hangman/score", json={"result": "win"})
    assert out.status_code == 200
    assert out.get_json() == {"wins": 1, "losses": 0}
    assert mydb.hangman_scores.find_one({"user_id": "u1"})["wins"] == 1


def test_record_loss(client, login, mydb):  # pylint: disable=unused-argument
    """Posting a loss adds one loss."""
    login()
    out = client.post("/api/hangman/score", json={"result": "loss"})
    assert out.get_json() == {"wins": 0, "losses": 1}


def test_scores_add_up(client, login, mydb):  # pylint: disable=unused-argument
    """Several games add up, and GET returns the totals."""
    login()
    for result in ["win", "win", "loss"]:
        client.post("/api/hangman/score", json={"result": result})
    out = client.get("/api/hangman/score")
    assert out.get_json() == {"wins": 2, "losses": 1}


def test_scores_are_per_user(client, login, mydb):
    """One player's score doesn't show up for another."""
    mydb.hangman_scores.insert_one({"user_id": "someone-else", "wins": 5})
    login()
    out = client.get("/api/hangman/score")
    assert out.get_json() == {"wins": 0, "losses": 0}


@pytest.mark.parametrize("body", [{"result": "draw"}, {}, None])
def test_bad_result(client, login, mydb, body):
    """Anything other than win or loss is rejected and nothing is saved."""
    login()
    out = client.post("/api/hangman/score", json=body)
    assert out.status_code == 400
    assert "error" in out.get_json()
    assert mydb.hangman_scores.count_documents({}) == 0


@pytest.mark.parametrize("method", ["get", "post"])
def test_score_needs_login(client, method):
    """The score API redirects when logged out."""
    out = getattr(client, method)("/api/hangman/score")
    assert out.status_code == 302


def test_word_list_is_playable():
    """Every category has words that can be fully signed (no J or Z)."""
    data = json.loads(WORDS_PATH.read_text(encoding="utf-8"))
    assert data
    for name, words in data.items():
        playable = [w for w in words if w.isalpha() and w.isupper()]
        playable = [w for w in playable if "J" not in w and "Z" not in w]
        assert playable, f"{name} has no playable words"
