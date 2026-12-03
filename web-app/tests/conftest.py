"""Shared pytest fixtures for the web app tests."""

import mongomock
import pytest

from app import app as flask_app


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


@pytest.fixture(name="login")
def fixture_login(client, mocker):
    """Return a function that logs in a dummy user for protected routes."""

    def log_in(user_id="u1"):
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

    return log_in
