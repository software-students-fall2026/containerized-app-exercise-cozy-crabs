"""Database helpers for the web app"""

import os
from datetime import datetime, timezone
from functools import lru_cache

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import MongoClient

COLLECTION = "recordings"
ACCOUNTS = "accounts"


@lru_cache(
    maxsize=1
)  # Prevents the application from creating new clients when requesting the same URI
def get_client(uri):
    """Create the MongoDB client once and reuse it"""
    return MongoClient(uri)


def get_db():
    """Return the database named in MONGO_URI (defaults to local Mongo)"""
    uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017/voiceproject")
    return get_client(uri).get_default_database("voiceproject")


def _serialize(doc):
    """Turn the ObjectId into a string so JSON and templates work"""
    if doc is not None:
        doc["_id"] = str(doc["_id"])
    return doc


def insert_recording(
    audio_path, mode="free"
):  # "free" is a placeholder, can be replaced at any time once options are specified
    """Insert a new pending recording and return its id as a string"""
    doc = {
        "created_at": datetime.now(timezone.utc),
        "status": "pending",
        "audio_path": audio_path,
        "mode": mode,
    }
    result = get_db()[COLLECTION].insert_one(doc)
    return str(result.inserted_id)


def get_recording(recording_id):
    """Return one recording, or None if it's missing or the id is invalid"""
    try:
        object_id = ObjectId(recording_id)
    except (InvalidId, TypeError):
        return None
    return _serialize(get_db()[COLLECTION].find_one({"_id": object_id}))


def list_recordings(limit=50):
    """Return recordings, newest first"""
    cursor = get_db()[COLLECTION].find().sort("created_at", -1).limit(limit)
    return [_serialize(doc) for doc in cursor]


def create_account(username, password_hash):
    """Use the unique MongoDB document ID to reserve a username."""
    get_db()[ACCOUNTS].insert_one({"_id": username, "password_hash": password_hash})


def get_account(username):
    """Look up an account by its username."""
    return get_db()[ACCOUNTS].find_one({"_id": username})


def save_analysis(username, analysis):
    """Save scores and recorded audio for an account."""
    get_db()[COLLECTION].insert_one(
        {
            **analysis,
            "owner": username,
            "model": "YAMNet Lite",
            "status": "done",
            "created_at": datetime.now(timezone.utc),
        }
    )


def list_account_analyses(username):
    """Return the latest 50 analyses belonging to this account."""
    return list(
        get_db()[COLLECTION]
        .find(
            {"owner": username, "model": "YAMNet Lite"},
            {"scores": 1, "created_at": 1, "audio_type": 1},
        )
        .sort([("created_at", -1), ("_id", -1)])
        .limit(50)
    )


def get_account_audio(username, recording_id):
    """Fetch audio only when the recording belongs to this account."""
    try:
        object_id = ObjectId(recording_id)
    except (InvalidId, TypeError):
        return None
    return get_db()[COLLECTION].find_one(
        {"_id": object_id, "owner": username, "audio": {"$exists": True}},
        {"audio": 1, "audio_type": 1},
    )
