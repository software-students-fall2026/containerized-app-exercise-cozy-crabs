"""Tests for main.py"""

from unittest.mock import patch

import main


def test_process_pending():
    """Check that a pending recording is analyzed and saved"""
    recording = {
        "_id": "123",
        "audio_path": "/data/audio/test.wav",
    }

    stats = {"duration_sec": 1.0}
    sounds = [{"label": "Speech", "score": 0.91}]

    with patch("main.get_pending", return_value=[recording]):
        with patch("main.analyze", return_value=(stats, sounds)):
            with patch("main.save_result") as mock_save:
                handled = main.process_pending()

    assert handled == 1
    mock_save.assert_called_once_with("123", stats, sounds=sounds)


def test_process_pending_error():
    """Check that an analysis error is recorded"""
    recording = {
        "_id": "123",
        "audio_path": "/data/audio/test.wav",
    }

    with patch("main.get_pending", return_value=[recording]):
        with patch("main.analyze", side_effect=ValueError("Invalid audio")):
            with patch("main.mark_error") as mock_error:
                handled = main.process_pending()

    assert handled == 1
    mock_error.assert_called_once_with("123", "Invalid audio")


def test_process_pending_empty():
    """Check that nothing happens when there are no pending recordings"""
    with patch("main.get_pending", return_value=[]):
        handled = main.process_pending()

    assert handled == 0
