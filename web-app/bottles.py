"""Helper functions for adding predicted letters to shared bottles."""

from datetime import datetime, timezone

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from db import get_db

MAX_BOTTLE_LETTERS = 50


def add_letter_to_bottle(letter):
    """Add a letter to the shared bottle. Opens another bottle if current one is full."""
    bottles = get_db().bottles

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
            return bottle

        bottles.update_one(
            {
                "status": "open",
                "letter_count": {"gte": MAX_BOTTLE_LETTERS},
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
