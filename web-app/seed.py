"""Seeds sample ASL letter predictions into MongoDB."""

from datetime import datetime, timezone

from db import get_db

SAMPLE_PREDICTIONS = [
    {"letter": "H", "confidence": 0.96},
    {"letter": "U", "confidence": 0.94},
    {"letter": "S", "confidence": 0.98},
    {"letter": "S", "confidence": 0.97},
]


def seed(user_id=None):
    """Insert sample letter predictions for a specific user."""
    database = get_db()
    now = datetime.now(timezone.utc)

    docs = []
    for item in SAMPLE_PREDICTIONS:
        doc = {
            "letter": item["letter"],
            "confidence": item["confidence"],
            "created_at": now,
        }
        if user_id is not None:
            doc["user_id"] = user_id
        docs.append(doc)

    database.predictions.insert_many(docs)


if __name__ == "__main__":
    seed()
