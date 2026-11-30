"""Integration coverage for private analysis history."""

import json
import re
from io import BytesIO

from werkzeug.security import check_password_hash

import database
from app import app


def token(client, path):
    """Read the session's CSRF token from a form."""
    response = client.get(path)
    return re.search(rb'name="csrf_token" value="([^"]+)"', response.data)[1].decode()


def submit_account(client, path, username, password="test-password"):
    """Submit an account form with its CSRF token."""
    return client.post(
        path,
        data={
            "username": username,
            "password": password,
            "csrf_token": token(client, path),
        },
    )


def upload(scores):
    """Build a fresh multipart recording request."""
    return {
        "audio": (BytesIO(b"sample audio bytes"), "recording.webm", "audio/webm"),
        "scores": json.dumps(scores),
        "owner": "history_bob",
    }


def test_account_analysis_is_private(test_db):
    """Only the owner can save and view the recording's analysis."""
    accounts = test_db[database.ACCOUNTS]
    names = {"_id": {"$in": ["history_alice", "history_bob"]}}
    accounts.delete_many(names)
    try:
        alice = app.test_client()
        bob = app.test_client()
        guest = app.test_client()
        scores = [{"name": "Speech", "score": 0.8}]

        assert guest.get("/history").location == "/login"
        assert guest.post("/api/analyses", data=upload(scores)).status_code == 401
        assert submit_account(alice, "/signup", "History_Alice").status_code == 303
        assert submit_account(bob, "/signup", "history_bob").status_code == 303
        assert submit_account(guest, "/signup", "HISTORY_ALICE").status_code == 400
        account = accounts.find_one({"_id": "history_alice"})
        assert check_password_hash(account["password_hash"], "test-password")
        assert account["password_hash"] != "test-password"

        assert alice.post("/api/analyses", data=upload(scores)).status_code == 403
        csrf = token(alice, "/record")
        headers = {"X-CSRF-Token": csrf}
        invalid = upload([{"name": "Speech", "score": 2}])
        assert (
            alice.post("/api/analyses", data=invalid, headers=headers).status_code
            == 400
        )
        assert (
            alice.post(
                "/api/analyses", data=upload(scores), headers=headers
            ).status_code
            == 201
        )
        history = alice.get("/history").data
        assert b"Speech" in history
        audio_url = re.search(rb'src="(/history/[^"]+/audio)"', history)[1].decode()
        assert bob.get(audio_url).status_code == 404
        assert guest.get(audio_url).status_code == 401
        assert alice.get(audio_url).data == b"sample audio bytes"
        partial = alice.get(audio_url, headers={"Range": "bytes=0-5"})
        assert partial.status_code == 206
        assert partial.data == b"sample"
        assert b"Speech" not in bob.get("/history").data

        assert alice.post("/logout", data={"csrf_token": csrf}).status_code == 303
        assert alice.get("/history").location == "/login"
        assert (
            submit_account(
                alice, "/login", "history_alice", "wrong-password"
            ).status_code
            == 400
        )
        assert submit_account(alice, "/login", "history_alice").status_code == 303
        assert b"80.0%" in alice.get("/history").data
    finally:
        accounts.delete_many(names)
