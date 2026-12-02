"""Stub Flask app for the subsystem"""

import os
import uuid

from flask import Flask, render_template, jsonify, request
from database import list_recordings, get_recording, insert_recording

app = Flask(__name__)


@app.route("/")
def index():
    """Return a Hello World message"""
    return render_template("index.html")


@app.route("/record")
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
def stats():
    """Show statistics across past recordings."""
    recordings = list_recordings(limit=1000)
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
def history():
    """Show previous recordings."""
    recordings = list_recordings()
    return render_template(
        "history.html",
        recordings=recordings,
    )


@app.route("/recording/<recording_id>")
def recording_detail(recording_id):
    """Show details for one recording."""
    recording = get_recording(recording_id)
    if recording is None:
        return "Recording not found", 404
    return render_template(
        "recording_detail.html",
        recording=recording,
    )


@app.route("/api/recordings", methods=["POST"])
def upload_recording():
    """Save an uploaded clip and queue it for analysis"""
    # Grab the file if it exists, if not return an error with correct format
    clip = request.files.get("audio")
    if clip is None or clip.filename == "":
        return jsonify(error="No audio file uploaded"), 400

    # Create a directory for audio files if it doesn't exist or if .env isn't present
    audio_dir = os.environ.get("AUDIO_DIR", "audio")
    os.makedirs(audio_dir, exist_ok=True)

    # uuid ensures two file names will not be the same, and will not be named externally
    path = os.path.join(audio_dir, f"{uuid.uuid4().hex}.webm")
    clip.save(path)

    return jsonify(id=insert_recording(path)), 201


@app.route("/api/recordings/<recording_id>")
def recording_status(recording_id):
    """Return one recording so the page can poll for its result"""
    doc = get_recording(recording_id)
    if doc is None:
        return jsonify(error="Not found"), 404
    return jsonify(doc)


if __name__ == "__main__":  # pragma: no cover
    app.run(host="0.0.0.0", port=5000)
