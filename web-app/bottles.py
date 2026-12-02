"""Helper functions for adding predicted letters to shared bottles."""

from datetime import datetime, timezone

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from db import get_db

MAX_BOTTLE_LETTERS = 50


def add_letter_to_bottle(letter, user_id):
    """Add a user's predicted letter to the shared bottle. Opens another bottle if current one is full."""
    bottles = get_db().bottles

    entry = {
        "id": str(ObjectId()),
        "letter": letter,
        "user_id": str(user_id)
    }

    while True:
        bottle = bottles.find_one_and_update(
            {
                "status": "open",
                "letter_count": {"$lt": MAX_BOTTLE_LETTERS},
            },
            {
                "$push": {"letters": letter},
                "$inc": {"letter_count": 1},
            },
            return_document=ReturnDocument.AFTER,
        )

        if bottle is not None:
            if bottle["letter_count"] >= MAX_BOTTLE_LETTERS:
                bottles.update_one(
                    {"_id": bottle["_id"]},
                    {"$set": {"status": "closed"}},
                )
            return bottle

        bottles.update_one(
            {
                "status": "open",
                "letter_count": {"$gte": MAX_BOTTLE_LETTERS},
            },
            {"$set": {"status": "closed"}},
        )

        try:
            bottles.insert_one(
                {
                    "letters": [],
                    "letter_count": 0,
                    "status": "open",
                    "created_at": datetime.now(timezone.utc),
                }
            )
        except DuplicateKeyError:
            pass
