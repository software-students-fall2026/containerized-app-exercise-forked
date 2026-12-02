"""Tests for db.py."""

import mongomock

import db


def test_database(mocker):
    """Check db helper."""
    db.get_client.cache_clear()
    fake_mongo = mongomock.MongoClient()
    mocker.patch("db.MongoClient", return_value=fake_mongo)

    assert db.get_db() is not None
    db.get_client.cache_clear()
