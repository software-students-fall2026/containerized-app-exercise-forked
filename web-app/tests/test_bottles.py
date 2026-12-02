"""Tests for adding predicted letters to shared bottles."""

import mongomock
import pytest
from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from bottles import add_letter_to_bottle


@pytest.fixture(name="mydb")
def mock_database(mocker):
    """Creates a dummy database."""
    database = mongomock.MongoClient().db
    mocker.patch("bottles.get_db", return_value=database)
    return database


def test_add_letter(mydb):
    """Test adding a letter to an open bottle."""
    bottle_id = mydb.bottles.insert_one(
        {
            "letters": [],
            "letter_count": 0,
            "status": "open",
        }
    ).inserted_id

    result = add_letter_to_bottle("A", "u1")

    bottle = mydb.bottles.find_one({"_id": bottle_id})

    assert result["_id"] == bottle_id
    assert bottle["letter_count"] == 1
    assert bottle["status"] == "open"
    assert len(bottle["letters"]) == 1
    assert bottle["letters"][0]["letter"] == "A"
    assert bottle["letters"][0]["user_id"] == "u1"
    assert ObjectId.is_valid(bottle["letters"][0]["id"])


def test_create_bottle(mydb):
    """Test creating a bottle there are none."""
    result = add_letter_to_bottle("B", "u1")

    bottle = mydb.bottles.find_one({"_id": result["_id"]})

    assert mydb.bottles.count_documents({}) == 1
    assert bottle["letter_count"] == 1
    assert bottle["status"] == "open"
    assert bottle["letters"][0]["letter"] == "B"
    assert "created_at" in bottle


def test_close_full_bottle(mydb):
    """Test closing a bottle when there are 50 letters."""
    bottle_id = mydb.bottles.insert_one(
        {
            "letters": [
                {"id": str(ObjectId()), "letter": "A", "user_id": "u2"}
                for _ in range(49)
            ],
            "letter_count": 49,
            "status": "open",
        }
    ).inserted_id

    add_letter_to_bottle("Z", "u1")

    bottle = mydb.bottles.find_one({"_id": bottle_id})

    assert bottle["letter_count"] == 50
    assert len(bottle["letters"]) == 50
    assert bottle["status"] == "closed"
    assert bottle["letters"][-1]["letter"] == "Z"
    assert bottle["letters"][-1]["user_id"] == "u1"


def test_new_bottle_after_full(mydb):
    """Test closing a full bottle and opening another."""
    full_letters = [
        {"id": str(ObjectId()), "letter": "A", "user_id": "u2"} for _ in range(50)
    ]
    old_id = mydb.bottles.insert_one(
        {
            "letters": full_letters,
            "letter_count": 50,
            "status": "open",
        }
    ).inserted_id

    result = add_letter_to_bottle("C", "u1")

    old_bottle = mydb.bottles.find_one({"_id": old_id})
    new_bottle = mydb.bottles.find_one({"_id": result["_id"]})

    assert mydb.bottles.count_documents({}) == 2
    assert old_bottle["status"] == "closed"
    assert old_bottle["letter_count"] == 50
    assert old_bottle["letters"] == full_letters
    assert new_bottle["_id"] != old_id
    assert new_bottle["status"] == "open"
    assert new_bottle["letter_count"] == 1
    assert new_bottle["letters"][0]["letter"] == "C"


def test_user_id_and_unique_entries(mydb):
    """Test converting user IDs to strings and assigning unique entry IDs."""
    user_id = ObjectId()

    add_letter_to_bottle("A", user_id)
    add_letter_to_bottle("B", user_id)

    bottle = mydb.bottles.find_one({})
    first, second = bottle["letters"]

    assert bottle["letter_count"] == 2
    assert first["user_id"] == str(user_id)
    assert second["user_id"] == str(user_id)
    assert first["id"] != second["id"]


def test_duplicate_key_retry(mocker):
    """Test retrying when another request creates the bottle first."""
    mydb = mocker.MagicMock()
    mocker.patch("bottles.get_db", return_value=mydb)

    bottle = {"_id": ObjectId(), "letter_count": 1}
    mydb.bottles.find_one_and_update.side_effect = [None, bottle]
    mydb.bottles.insert_one.side_effect = DuplicateKeyError(
        "An open bottle already exists"
    )

    result = add_letter_to_bottle("D", "u1")

    assert result == bottle
    assert mydb.bottles.find_one_and_update.call_count == 2
    mydb.bottles.insert_one.assert_called_once()
