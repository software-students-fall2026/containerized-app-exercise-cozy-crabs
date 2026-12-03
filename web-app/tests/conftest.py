"""Shared fixtures for database integration tests"""

import os

import pytest
import database
from app import app as web_app


@pytest.fixture
def app(monkeypatch):
    """Provide the Flask application to pytest-flask."""
    monkeypatch.setitem(web_app.config, "TESTING", True)
    return web_app


@pytest.fixture
def account_client(client):
    """Return a browser client with an authenticated test session."""
    with client.session_transaction() as session:
        session["username"] = "tester"
        session["csrf_token"] = "test-token"
    return client


@pytest.fixture(autouse=True)
def test_db(monkeypatch):
    """Connect to a real MongoDB test database"""
    uri = os.environ.get(
        "TEST_MONGO_URI", "mongodb://localhost:27017/voiceproject_web_test"
    )

    monkeypatch.setenv("MONGO_URI", uri)
    database.get_client.cache_clear()

    db = database.get_db()

    # Start each test with an empty collection
    db[database.COLLECTION].delete_many({})
    db[database.ACCOUNTS].delete_many({})

    yield db

    # Clean up after the test
    db[database.COLLECTION].delete_many({})
    db[database.ACCOUNTS].delete_many({})
    database.get_client(uri).close()
    database.get_client.cache_clear()
