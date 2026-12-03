"""ML client. Classifies sounds in pending recordings and saves the results"""

import time

from pymongo.errors import PyMongoError

from analysis import analyze
from database import get_pending, mark_error, save_result


def process_pending():
    """Analyze every pending recording and return how many were handled"""
    handled = 0
    for doc in get_pending(limit=10):
        try:
            stats, sounds = analyze(doc["audio_path"])
        except (ValueError, OSError) as error:
            mark_error(doc["_id"], str(error))
        else:
            save_result(doc["_id"], stats, sounds=sounds)
        handled += 1
    return handled


def run(wait_seconds=2, max_loops=None):
    """Poll for pending recordings, forever unless max_loops is set"""
    print("ML client is running", flush=True)
    loops = 0
    while max_loops is None or loops < max_loops:
        try:
            process_pending()
        except PyMongoError as error:
            print(f"Database not ready: {error}", flush=True)
        loops += 1
        time.sleep(wait_seconds)


if __name__ == "__main__":  # pragma: no cover
    run()
