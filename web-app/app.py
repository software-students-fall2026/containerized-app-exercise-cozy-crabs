"""Flask app for recording and sound analysis."""

import os
import re
import secrets
import uuid
from functools import wraps
from pathlib import Path

from flask import (
    Flask,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from database import (
    create_account,
    get_account,
    get_recording,
    insert_recording,
    list_recordings,
)

app = Flask(__name__)
secret_key = os.environ.get("SECRET_KEY")
if not secret_key or secret_key == "change-me":
    secret_key = secrets.token_hex(32)
app.config.update(SECRET_KEY=secret_key, SESSION_COOKIE_SAMESITE="Lax")


def csrf_token():
    """Get the token used by forms and the recording upload."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


app.jinja_env.globals["csrf_token"] = csrf_token


def check_csrf(token):
    """Reject requests made without this browser's form token."""
    expected = session.get("csrf_token")
    if not expected or not token or not token.isascii():
        abort(400)
    if not secrets.compare_digest(expected, token):
        abort(400)


def account_required(view):
    """Send signed-out visitors to the account page."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if "username" not in session:
            return redirect(url_for("account"))
        return view(*args, **kwargs)

    return wrapped


@app.route("/account", methods=["GET", "POST"])
def account():
    """Create an account or sign in."""
    if request.method == "GET" or "username" in session:
        return render_template("account.html")

    check_csrf(request.form.get("csrf_token"))
    username = request.form.get("username", "").strip().lower()
    password = request.form.get("password", "")
    action = request.form.get("action")

    if action == "register":
        if (
            not re.fullmatch(r"[a-z0-9_]{3,32}", username)
            or not 8 <= len(password) <= 128
        ):
            return (
                render_template(
                    "account.html",
                    error=(
                        "Use 3–32 letters, numbers or underscores "
                        "and an 8–128 character password."
                    ),
                ),
                400,
            )
        if not create_account(username, generate_password_hash(password)):
            return render_template("account.html", error="Username already taken."), 409
    elif action == "login":
        user = None
        if len(username) <= 32 and len(password) <= 128:
            user = get_account(username)
        if user is None or not check_password_hash(user["password_hash"], password):
            return (
                render_template("account.html", error="Invalid username or password."),
                401,
            )
    else:
        abort(400)

    session.clear()
    session["username"] = username
    return redirect(url_for("history"))


@app.post("/logout")
def logout():
    """End the current session."""
    check_csrf(request.form.get("csrf_token"))
    session.clear()
    return redirect(url_for("account"))


@app.route("/")
def index():
    """Return a Hello World message"""
    return render_template("index.html")


@app.route("/record")
@account_required
def record():
    """Show the microphone recorder."""
    return render_template("record.html")


def get_done_recordings(recordings):
    """Return completed recordings that have stats."""
    done_recordings = []
    for rec in recordings:
        if rec.get("status") == "done":
            if rec.get("stats") is not None:
                done_recordings.append(rec)
    return done_recordings


def get_summary_stats(done_recordings):
    """Calculate summary stats."""
    durations = []
    loudness_vals = []
    max_loudness_vals = []
    for rec in done_recordings:
        rec_stats = rec["stats"]
        if "duration_sec" in rec_stats:
            durations.append(rec_stats["duration_sec"])
        if "avg_loudness_db" in rec_stats:
            loudness_vals.append(rec_stats["avg_loudness_db"])
        if "max_loudness_db" in rec_stats:
            max_loudness_vals.append(rec_stats["max_loudness_db"])
    if len(durations) > 0:
        avg_duration = sum(durations) / len(durations)
    else:
        avg_duration = 0
    if len(loudness_vals) > 0:
        avg_loudness = sum(loudness_vals) / len(loudness_vals)
    else:
        avg_loudness = 0
    if len(max_loudness_vals) > 0:
        maximum_loudness = max(max_loudness_vals)
    else:
        maximum_loudness = 0
    return avg_duration, avg_loudness, maximum_loudness


def get_chart_data(done_recordings):
    """Prepare data for the charts."""
    rec_dates = []
    avg_loudness_chart = []
    max_loudness_chart = []
    recs_per_day = {}
    for rec in done_recordings:
        rec_stats = rec["stats"]

        if rec.get("created_at") is not None:
            date = rec["created_at"].strftime("%m/%d")
            if date in recs_per_day:
                recs_per_day[date] += 1
            else:
                recs_per_day[date] = 1
            if "avg_loudness_db" in rec_stats:
                if "max_loudness_db" in rec_stats:
                    rec_dates.append(date)
                    avg_loudness_chart.append(rec_stats["avg_loudness_db"])
                    max_loudness_chart.append(rec_stats["max_loudness_db"])
    recs_day_dates = list(recs_per_day.keys())
    recs_day_counts = list(recs_per_day.values())
    return (
        rec_dates,
        avg_loudness_chart,
        max_loudness_chart,
        recs_day_dates,
        recs_day_counts,
    )


@app.route("/stats")
@account_required
def stats():
    """Show statistics across past recordings."""
    recordings = list_recordings(limit=1000, owner_id=session["username"])
    num_recordings = len(recordings)
    done_recordings = get_done_recordings(
        list(reversed(recordings))
    )  # Oldest first for chart
    avg_duration, avg_loudness, maximum_loudness = get_summary_stats(done_recordings)
    (
        rec_dates,
        avg_loudness_chart,
        max_loudness_chart,
        recs_day_dates,
        recs_day_counts,
    ) = get_chart_data(done_recordings)
    return render_template(
        "stats.html",
        num_recordings=num_recordings,
        avg_duration=avg_duration,
        avg_loudness=avg_loudness,
        maximum_loudness=maximum_loudness,
        recording_dates=rec_dates,
        avg_loudness_chart=avg_loudness_chart,
        max_loudness_chart=max_loudness_chart,
        recs_day_dates=recs_day_dates,
        recs_day_counts=recs_day_counts,
    )


@app.route("/history")
@account_required
def history():
    """Show previous recordings."""
    recordings = list_recordings(limit=0, owner_id=session["username"])
    return render_template(
        "history.html",
        recordings=recordings,
    )


@app.route("/recording/<recording_id>")
@account_required
def recording_detail(recording_id):
    """Show details for one recording."""
    recording = get_recording(recording_id, owner_id=session["username"])
    if recording is None:
        return "Recording not found", 404
    return render_template(
        "recording_detail.html",
        recording=recording,
    )


@app.get("/recording/<recording_id>/audio")
@account_required
def recording_audio(recording_id):
    """Stream an account's saved clip, including browser range requests."""
    recording = get_recording(recording_id, owner_id=session["username"])
    if not recording or not recording.get("audio_path"):
        abort(404)

    path = Path(recording["audio_path"]).resolve()
    audio_dir = Path(os.environ.get("AUDIO_DIR", "audio")).resolve()
    if not path.is_relative_to(audio_dir) or not path.is_file():
        abort(404)
    response = send_file(path, mimetype="audio/webm")
    response.cache_control.private = True
    response.cache_control.no_store = True
    return response


@app.route("/api/recordings", methods=["POST"])
def upload_recording():
    """Save an uploaded clip and queue it for analysis"""
    if "username" not in session:
        return jsonify(error="Sign in to record"), 401
    check_csrf(request.headers.get("X-CSRF-Token"))

    # Grab the file if it exists, if not return an error with correct format
    clip = request.files.get("audio")
    if clip is None or clip.filename == "":
        return jsonify(error="No audio file uploaded"), 400

    # Create a directory for audio files if it doesn't exist or if .env isn't present
    audio_dir = os.environ.get("AUDIO_DIR", "audio")
    os.makedirs(audio_dir, exist_ok=True)

    # uuid ensures two file names will not be the same, and will not be named externally
    path = os.path.join(audio_dir, f"{uuid.uuid4().hex}.webm")
    try:
        clip.save(path)
        recording_id = insert_recording(path, owner_id=session["username"])
    except Exception:
        Path(path).unlink(missing_ok=True)
        raise
    return jsonify(id=recording_id), 201


@app.route("/api/recordings/<recording_id>")
def recording_status(recording_id):
    """Return one recording so the page can poll for its result"""
    if "username" not in session:
        return jsonify(error="Sign in to view recordings"), 401
    doc = get_recording(recording_id, owner_id=session["username"])
    if doc is None:
        return jsonify(error="Not found"), 404
    doc.pop("audio_path", None)
    doc.pop("error", None)
    return jsonify(doc)


if __name__ == "__main__":  # pragma: no cover
    app.run(host="0.0.0.0", port=5000)
