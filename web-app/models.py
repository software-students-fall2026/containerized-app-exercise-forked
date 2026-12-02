"""User model and database helpers for Flask-Login."""

from bson import ObjectId
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash
from db import get_db


class User(UserMixin):
    """Represents a logged-in user."""

    def __init__(self, doc):
        self.id = str(doc["_id"])
        self.username = doc["username"]
        self.password_hash = doc["password_hash"]

    def check_password(self, password):
        """Return True if the password matches the stored hash."""
        return check_password_hash(self.password_hash, password)


def get_user_by_id(user_id):
    """Find a user by their MongoDB ID string."""
    if not ObjectId.is_valid(user_id):
        return None

    doc = get_db().users.find_one({"_id": ObjectId(user_id)})
    if doc is None:
        return None

    return User(doc)


def get_user_by_username(username):
    """Find a user by their username."""
    doc = get_db().users.find_one({"username": username})
    if doc is None:
        return None

    return User(doc)


def create_user(username, password):
    """Create a new user in MongoDB, or return None if the username exists."""
    users = get_db().users

    if users.find_one({"username": username}):
        return None

    result = users.insert_one(
        {
            "username": username,
            "password_hash": generate_password_hash(password),
        }
    )
    return get_user_by_id(str(result.inserted_id))
