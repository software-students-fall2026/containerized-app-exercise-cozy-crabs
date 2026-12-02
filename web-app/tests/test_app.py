"""Placeholder tests for the web app"""

import io
import os

from datetime import datetime
import app as app_module
from app import app, get_done_recordings, get_summary_stats, get_chart_data

import database


def test_index():
    """The home page should load and say 'Hello, world!'"""
    client = app.test_client()
    response = client.get("/")
    assert response.status_code == 200
    assert (
        b"Cozy Crabs" in response.data
    )  # The 'b' converts it to a bytes-like object so the test works properly


def test_record_page():
    """The recorder page should load."""
    client = app.test_client()
    response = client.get("/record")
    assert response.status_code == 200
    assert b"Microphone recorder" in response.data


def test_get_done_recordings():
    """Test filtering completed recordings."""
    recordings = [
        {"status": "done", "stats": {"duration_sec": 10}},
        {"status": "pending", "stats": None},
        {"status": "done", "stats": None},
    ]
    result = get_done_recordings(recordings)
    assert len(result) == 1
    assert result[0]["status"] == "done"


def test_get_summary_stats():
    """Test summary statistic calculations."""
    recordings = [
        {"stats": {"duration_sec": 10, "avg_loudness_db": 20, "max_loudness_db": 30}},
        {"stats": {"duration_sec": 20, "avg_loudness_db": 40, "max_loudness_db": 50}},
    ]
    avg_duration, avg_loudness, maximum_loudness = get_summary_stats(recordings)
    assert avg_duration == 15
    assert avg_loudness == 30
    assert maximum_loudness == 50


def test_get_chart_data():
    """Test chart data preparation."""
    recordings = [
        {
            "created_at": datetime(2026, 11, 30),
            "stats": {"avg_loudness_db": 20, "max_loudness_db": 40},
        },
        {
            "created_at": datetime(2026, 11, 30),
            "stats": {"avg_loudness_db": 30, "max_loudness_db": 50},
        },
    ]
    result = get_chart_data(recordings)
    assert result[0] == ["11/30", "11/30"]
    assert result[1] == [20, 30]
    assert result[2] == [40, 50]
    assert result[3] == ["11/30"]
    assert result[4] == [2]


def test_history():
    """Test recording history page."""
    client = app.test_client()
    response = client.get("/history")
    assert response.status_code == 200
    assert b"Recording history" in response.data


def test_recording_detail(monkeypatch):
    """Test recording detail page."""
    recording = {
        "_id": "123",
        "created_at": datetime(2026, 12, 1),
        "status": "done",
        "transcript": "Test recording",
        "stats": {
            "duration_sec": 10,
            "avg_loudness_db": 20,
            "max_loudness_db": 30,
            "min_loudness_db": 10,
        },
        "sounds": [
            {"name": "Speech", "score": 0.8},
        ],
    }
    monkeypatch.setattr(app_module, "get_recording", lambda recording_id: recording)
    client = app_module.app.test_client()
    response = client.get("/recording/123")

    assert response.status_code == 200
    assert b"Recording details" in response.data
    assert b"Test recording" in response.data
    assert b"Speech" in response.data


def test_recording_detail_not_found(monkeypatch):
    """Test missing recording detail page."""
    monkeypatch.setattr(app_module, "get_recording", lambda recording_id: None)
    client = app_module.app.test_client()
    response = client.get("/recording/not-real")
    assert response.status_code == 404


def test_recording_detail_missing_analysis(monkeypatch):
    """Test recording detail without analysis data."""
    recording = {
        "_id": "123",
        "created_at": datetime(2026, 12, 1),
        "status": "pending",
    }
    monkeypatch.setattr(app_module, "get_recording", lambda recording_id: recording)
    client = app_module.app.test_client()
    response = client.get("/recording/123")

    assert response.status_code == 200
    assert b"No transcript available." in response.data
    assert b"No audio statistics available." in response.data
    assert b"No detected sounds available." in response.data


def test_stats_page(test_db):
    """The stats page renders with finished recordings"""
    test_db[database.COLLECTION].insert_one(
        {
            "created_at": datetime(2026, 11, 30, 12, 0),
            "status": "done",
            "stats": {
                "duration_sec": 3.0,
                "avg_loudness_db": -30.0,
                "max_loudness_db": -10.0,
                "min_loudness_db": -50.0,
            },
        }
    )
    response = app.test_client().get("/stats")
    assert response.status_code == 200
    assert b"Recording statistics" in response.data


def test_history_shows_top_sounds(test_db):
    """History lists the top detected sounds"""
    test_db[database.COLLECTION].insert_one(
        {
            "created_at": datetime(2026, 11, 30, 12, 0),
            "status": "done",
            "stats": {"duration_sec": 3.0, "avg_loudness_db": -30.0},
            "sounds": [{"name": "Speech", "score": 0.9}],
        }
    )
    response = app.test_client().get("/history")
    assert b"Speech (90%)" in response.data


def test_upload_saves_file_and_pending_doc(tmp_path, monkeypatch, test_db):
    """Uploading a clip stores the file and queues a pending recording"""
    # Temporarily send test audio files to a test directory, then change back
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path))
    response = app.test_client().post(
        "/api/recordings",
        data={"audio": (io.BytesIO(b"fake audio"), "clip.webm")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 201
    doc = test_db[database.COLLECTION].find_one()
    assert doc["status"] == "pending"
    assert os.path.exists(doc["audio_path"])


def test_upload_without_file_is_rejected():
    """A request with no audio gets a 400"""
    assert app.test_client().post("/api/recordings").status_code == 400


def test_status_found_and_missing():
    """Known ids return the recording; bad ids return 404"""
    recording_id = database.insert_recording("/data/audio/a.webm")
    client = app.test_client()
    response = client.get(f"/api/recordings/{recording_id}")
    assert response.status_code == 200
    assert response.get_json()["status"] == "pending"
    assert client.get("/api/recordings/not-an-id").status_code == 404
