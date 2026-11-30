"""Flask routes for the recorder and private analysis history."""

import json
import os
import re
import secrets
from io import BytesIO

from flask import (
    Flask,
    abort,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from pymongo.errors import DuplicateKeyError, PyMongoError
from werkzeug.security import check_password_hash, generate_password_hash

import database

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE") == "1",
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=16 * 1024,
)
USERNAME = re.compile(r"[a-z0-9_]{3,32}")
DUMMY_PASSWORD_HASH = generate_password_hash(secrets.token_hex(32))
MAX_AUDIO_BYTES = 15 * 1024 * 1024
AUDIO_TYPES = {
    "audio/webm",
    "audio/ogg",
    "audio/mp4",
    "audio/wav",
    "audio/mpeg",
    "audio/aac",
}


@app.context_processor
def account_context():
    """Make the account and CSRF token helper available to templates."""
    return {"username": session.get("username"), "csrf_token": csrf_token}


def csrf_token():
    """Create a form token once per session."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def require_csrf(token):
    """Reject changes without a token from the current session."""
    expected = session.get("csrf_token")
    if (
        not token
        or not expected
        or not secrets.compare_digest(token.encode("utf-8"), expected.encode("utf-8"))
    ):
        abort(403)


@app.after_request
def prevent_private_caching(response):
    """Keep account pages and API responses out of shared caches."""
    if request.endpoint in {
        "index",
        "record",
        "account",
        "logout",
        "history",
        "save_analysis",
        "history_audio",
    }:
        response.cache_control.no_store = True
    return response


@app.errorhandler(PyMongoError)
def database_unavailable(error):
    """Return a temporary failure when an account or history query fails."""
    app.logger.error("MongoDB request failed: %s", type(error).__name__)
    return "The database is temporarily unavailable.", 503


@app.get("/")
def index():
    """Show the home page."""
    return render_template("index.html")


@app.get("/record")
def record():
    """Show the microphone recorder."""
    return render_template("record.html")


@app.route("/signup", methods=["GET", "POST"], defaults={"signup": True})
@app.route("/login", methods=["GET", "POST"], defaults={"signup": False})
def account(signup):
    """Register or authenticate a local account."""
    if request.method == "GET":
        return render_template("account.html", signup=signup)

    require_csrf(request.form.get("csrf_token"))
    username = request.form.get("username", "").strip().lower()
    password = request.form.get("password", "")
    if signup:
        if not USERNAME.fullmatch(username) or not 8 <= len(password) <= 128:
            error = "Use a valid username and a password of 8 to 128 characters."
        else:
            try:
                database.create_account(username, generate_password_hash(password))
                error = None
            except DuplicateKeyError:
                error = "That username is already taken."
    else:
        error = "Incorrect username or password."
        if USERNAME.fullmatch(username) and 8 <= len(password) <= 128:
            user = database.get_account(username)
            password_hash = user["password_hash"] if user else DUMMY_PASSWORD_HASH
            if check_password_hash(password_hash, password) and user:
                error = None

    if error:
        return render_template("account.html", signup=signup, error=error), 400
    session.clear()
    session["username"] = username
    return redirect(url_for("record"), code=303)


@app.post("/logout")
def logout():
    """Sign out of the current session."""
    require_csrf(request.form.get("csrf_token"))
    session.clear()
    return redirect(url_for("index"), code=303)


@app.get("/history")
def history():
    """Show saved analyses owned by the signed-in user."""
    username = session.get("username")
    if not username:
        return redirect(url_for("account", signup=False))
    return render_template(
        "history.html", recordings=database.list_account_analyses(username)
    )


def valid_sound(sound):
    """Check the shape and range of a single browser-generated score."""
    if not isinstance(sound, dict):
        return False
    name = sound.get("name")
    score = sound.get("score")
    return (
        isinstance(name, str)
        and 0 < len(name.strip()) <= 120
        and type(score) in (int, float)
        and 0 <= score <= 1
    )


@app.post("/api/analyses")
def save_analysis():
    """Persist scores and audio under the authenticated session's owner."""
    username = session.get("username")
    if not username:
        abort(401)
    require_csrf(request.headers.get("X-CSRF-Token"))
    request.max_content_length = MAX_AUDIO_BYTES + 16 * 1024
    recording = request.files.get("audio")
    if recording is None or recording.mimetype not in AUDIO_TYPES:
        abort(400)
    try:
        scores = json.loads(request.form.get("scores", ""))
    except (ValueError, RecursionError):
        abort(400)
    if (
        not isinstance(scores, list)
        or not 1 <= len(scores) <= 5
        or not all(valid_sound(sound) for sound in scores)
    ):
        abort(400)

    audio = recording.stream.read(MAX_AUDIO_BYTES + 1)
    if not audio:
        abort(400)
    if len(audio) > MAX_AUDIO_BYTES:
        abort(413)
    database.save_analysis(
        username,
        {
            "audio": audio,
            "audio_type": recording.mimetype,
            "scores": [
                {"name": sound["name"], "score": sound["score"]} for sound in scores
            ],
        },
    )
    return "", 201


@app.get("/history/<recording_id>/audio")
def history_audio(recording_id):
    """Stream the signed-in owner's recording with byte-range support."""
    username = session.get("username")
    if not username:
        abort(401)
    recording = database.get_account_audio(username, recording_id)
    if recording is None:
        abort(404)
    response = send_file(BytesIO(recording["audio"]), mimetype=recording["audio_type"])
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


if __name__ == "__main__":  # pragma: no cover
    app.run(host="0.0.0.0", port=5000)
