"""Configures the Flask app and routes."""

import base64
from datetime import datetime, timezone
import os

import requests
from dotenv import load_dotenv
from flask import Flask, flash, jsonify, redirect, render_template, request, url_for
from flask_login import (
    LoginManager,
    current_user,
    login_required,
    login_user,
    logout_user,
)

from db import get_db
from models import create_user, get_user_by_id, get_user_by_username
from bottles import add_letter_to_bottle
from seed import seed

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", os.urandom(24))

ML_CLIENT_URL = os.getenv("ML_CLIENT_URL", "http://localhost:6700")

login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.init_app(app)


@login_manager.user_loader
def load_user(user_id):
    """Reload a user object from the session user ID."""
    return get_user_by_id(user_id)


@app.route("/")
@login_required
def index():
    """Render the home page."""
    return render_template("index.html")


@app.route("/api/frame", methods=["POST"])
@login_required
def forward_frame():
    """Forwards a camera frame from the browser to the ML client."""
    frame = request.files.get("frame")
    if frame is None:
        return jsonify({"error": "No frame provided"}), 400

    encoded_frame = base64.b64encode(frame.read()).decode("ascii")
    try:
        response = requests.post(
            f"{ML_CLIENT_URL}/predict",
            json={"frames": [encoded_frame], "user_id": str(current_user.id)},
            timeout=10,
        )
        data = response.json()
    except requests.RequestException as exc:
        return jsonify({"error": f"ML service unavailable: {exc}"}), 502
    except ValueError:
        return jsonify({"error": "Invalid response from ML service"}), 502

    if response.ok and data.get("letter"):
        user_id = str(current_user.id)
        result = get_db().predictions.update_one(
            {"user_id": {"$exists": False}},
            {"$set": {"user_id": user_id}},
            sort=[("_id", -1)],
        )
        if result.matched_count == 0:
            get_db().predictions.insert_one(
                {
                    "user_id": user_id,
                    "letter": data["letter"],
                    "confidence": data.get("confidence", 0),
                    "created_at": datetime.now(timezone.utc),
                }
            )
        add_letter_to_bottle(data["letter"], current_user.id)

    return jsonify(data), response.status_code


@app.route("/api/predictions", methods=["GET"])
@login_required
def get_predictions():
    """Return recent sign language predictions from MongoDB."""
    database = get_db()
    docs = list(
        database.predictions.find({"user_id": current_user.id})
        .sort("created_at", -1)
        .limit(20)
    )
    predictions = [
        {
            "id": str(doc["_id"]),
            "letter": doc.get("letter", ""),
            "confidence": doc.get("confidence", 0),
            "created_at": str(doc.get("created_at", "")),
        }
        for doc in docs
    ]
    return jsonify(predictions)


@app.route("/api/seed", methods=["POST"])
@login_required
def run_seed():
    """Insert sample letters into MongoDB."""
    seed(user_id=current_user.id)
    return jsonify({"status": "seeded"})


@app.route("/api/predictions", methods=["DELETE"])
@login_required
def clear_predictions():
    """Delete all stored predictions from MongoDB."""
    database = get_db()
    result = database.predictions.delete_many({"user_id": current_user.id})
    return jsonify({"deleted": result.deleted_count})


@app.route("/api/stats/letters")
@login_required
def letter_stats():
    """Count how many times each letter has been predicted."""
    pipeline = [
        {"$match": {"user_id": current_user.id}},
        {"$group": {"_id": "$letter", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ]
    results = get_db().predictions.aggregate(pipeline)
    return jsonify([{"letter": r["_id"], "count": r["count"]} for r in results])


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register a new user account."""
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Username and password are required.")
            return render_template("register.html")

        user = create_user(username, password)
        if user is None:
            flash("Username is already taken.")
            return render_template("register.html")

        login_user(user)
        return redirect(url_for("index"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log in an existing user."""
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_user_by_username(username)

        if user is None or not user.check_password(password):
            flash("Invalid username or password.")
            return render_template("login.html")

        login_user(user)
        return redirect(url_for("index"))

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    """Log out the current user."""
    logout_user()
    return redirect(url_for("login"))


@app.route("/bottles")
@login_required
def bottles_page():
    """Display the shared bottles."""
    bottles = list(get_db().bottles.find().sort("created_at", -1))
    return render_template("bottles.html", bottles=bottles)


if __name__ == "__main__":
    app.run()
