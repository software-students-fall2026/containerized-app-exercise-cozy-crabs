"""Placeholder tests for the web app"""

from datetime import datetime
import app as app_module
from app import app, get_done_recordings, get_summary_stats, get_chart_data


def test_index():
    """The home page should load and say 'Hello, world!'"""
    client = app.test_client()
    response = client.get("/")
    assert response.status_code == 200
    assert (
        b"Hello" in response.data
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
