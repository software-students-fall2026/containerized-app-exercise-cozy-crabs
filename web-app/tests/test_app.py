"""Tests for the web app."""

import io
import os
from datetime import datetime

from werkzeug.security import check_password_hash

import app as app_module
from app import app, get_done_recordings, get_summary_stats, get_chart_data

import database

TEST_PASSWORD = "example-password"


def test_index(client):
    """The home page should load and say 'Hello, world!'"""
    response = client.get("/")
    assert response.status_code == 200
    assert (
        b"Cozy Crabs" in response.data
    )  # The 'b' converts it to a bytes-like object so the test works properly


def test_record_page(account_client):
    """The recorder page should load."""
    response = account_client.get("/record")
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


def test_history(account_client):
    """Test recording history page."""
    response = account_client.get("/history")
    assert response.status_code == 200
    assert b"Recording history" in response.data


def test_recording_detail(monkeypatch, account_client):
    """Test recording detail page."""
    recording = {
        "_id": "123",
        "created_at": datetime(2026, 12, 1),
        "status": "done",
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
    monkeypatch.setattr(
        app_module, "get_recording", lambda recording_id, owner_id: recording
    )
    response = account_client.get("/recording/123")

    assert response.status_code == 200
    assert b"Recording details" in response.data
    assert b"80.0%" in response.data
    assert b"Speech" in response.data


def test_recording_detail_not_found(monkeypatch, account_client):
    """Test missing recording detail page."""
    monkeypatch.setattr(
        app_module, "get_recording", lambda recording_id, owner_id: None
    )
    response = account_client.get("/recording/not-real")
    assert response.status_code == 404


def test_recording_detail_missing_analysis(monkeypatch, account_client):
    """Test recording detail without analysis data."""
    recording = {
        "_id": "123",
        "created_at": datetime(2026, 12, 1),
        "status": "pending",
    }
    monkeypatch.setattr(
        app_module, "get_recording", lambda recording_id, owner_id: recording
    )
    response = account_client.get("/recording/123")

    assert response.status_code == 200
    assert b"No audio statistics available." in response.data
    assert b"No detected sounds available." in response.data


def test_stats_page(test_db, account_client):
    """The stats page renders with finished recordings"""
    test_db[database.COLLECTION].insert_one(
        {
            "owner_id": "tester",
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
    response = account_client.get("/stats")
    assert response.status_code == 200
    assert b"Recording statistics" in response.data


def test_history_shows_top_sounds(test_db, account_client):
    """History lists the top detected sounds"""
    test_db[database.COLLECTION].insert_one(
        {
            "owner_id": "tester",
            "created_at": datetime(2026, 11, 30, 12, 0),
            "status": "done",
            "stats": {"duration_sec": 3.0, "avg_loudness_db": -30.0},
            "sounds": [{"name": "Speech", "score": 0.9}],
        }
    )
    response = account_client.get("/history")
    assert b"Speech" in response.data


def test_upload_saves_file_and_pending_doc(
    tmp_path, monkeypatch, test_db, account_client
):
    """Uploading a clip stores the file and queues a pending recording"""
    # Temporarily send test audio files to a test directory, then change back
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path))
    response = account_client.post(
        "/api/recordings",
        data={"audio": (io.BytesIO(b"fake audio"), "clip.webm")},
        content_type="multipart/form-data",
        headers={"X-CSRF-Token": "test-token"},
    )
    assert response.status_code == 201
    doc = test_db[database.COLLECTION].find_one()
    assert doc["status"] == "pending"
    assert os.path.exists(doc["audio_path"])


def test_upload_without_file_is_rejected(account_client):
    """A request with no audio gets a 400"""
    response = account_client.post(
        "/api/recordings", headers={"X-CSRF-Token": "test-token"}
    )
    assert response.status_code == 400


def test_status_found_and_missing(account_client):
    """Known ids return the recording; bad ids return 404"""
    recording_id = database.insert_recording("/data/audio/a.webm", owner_id="tester")
    response = account_client.get(f"/api/recordings/{recording_id}")
    assert response.status_code == 200
    assert response.get_json()["status"] == "pending"
    assert account_client.get("/api/recordings/not-an-id").status_code == 404


def submit_account(client, username, password, action):
    """Submit an account form with the current session token."""
    client.get("/account")
    with client.session_transaction() as session:
        token = session["csrf_token"]
    return client.post(
        "/account",
        data={
            "username": username,
            "password": password,
            "action": action,
            "csrf_token": token,
        },
    )


def test_account_recordings_are_private(test_db, tmp_path, monkeypatch):
    """Verify password hashing and account-only history, analysis, and playback."""
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path))
    alice = app.test_client()
    bob = app.test_client()

    assert alice.get("/history").location == "/account"
    assert alice.post("/api/recordings").status_code == 401
    assert submit_account(alice, "Alice", TEST_PASSWORD, "register").status_code == 302
    account = test_db[database.ACCOUNTS].find_one({"_id": "alice"})
    assert check_password_hash(account["password_hash"], TEST_PASSWORD)
    assert "password" not in account
    assert submit_account(bob, "Alice", TEST_PASSWORD, "register").status_code == 409
    assert submit_account(bob, "Alice", "wrong-password", "login").status_code == 401
    assert submit_account(bob, "Bob", TEST_PASSWORD, "register").status_code == 302

    assert alice.post("/api/recordings").status_code == 400
    alice.get("/record")
    with alice.session_transaction() as session:
        token = session["csrf_token"]
    response = alice.post(
        "/api/recordings",
        data={"audio": (io.BytesIO(b"example clip"), "recording.webm")},
        headers={"X-CSRF-Token": token},
    )
    assert response.status_code == 201
    recording_id = response.json["id"]
    doc = test_db[database.COLLECTION].find_one({"owner_id": "alice"})
    assert str(doc["_id"]) == recording_id
    assert doc["status"] == "pending"

    # Mirror the result written onto this recording by the YAMNet worker.
    test_db[database.COLLECTION].update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "status": "done",
                "sounds": [{"name": "Typing", "score": 0.8}],
                "stats": {"duration_sec": 2, "avg_loudness_db": -20},
            }
        },
    )
    detail = f"/recording/{recording_id}"
    status = f"/api/recordings/{recording_id}"
    assert b"Typing" in alice.get("/history").data
    assert b"Typing" in alice.get(detail).data
    assert alice.get(status).json["stats"]["duration_sec"] == 2
    with alice.get(detail + "/audio", headers={"Range": "bytes=0-6"}) as audio:
        assert audio.status_code == 206
        assert audio.data == b"example"
    assert b"Typing" not in bob.get("/history").data
    for path in (detail, detail + "/audio", status):
        assert bob.get(path).status_code == 404

    assert alice.post("/logout", data={"csrf_token": token}).status_code == 302
    assert alice.get(status).status_code == 401
    assert submit_account(alice, "Alice", TEST_PASSWORD, "login").status_code == 302
    assert b"Typing" in alice.get("/history").data
