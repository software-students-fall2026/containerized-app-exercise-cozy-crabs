"""Fill the database with fake recordings for development"""

import random
from datetime import datetime, timedelta, timezone

from werkzeug.security import generate_password_hash

from database import COLLECTION, create_account, get_db

DEMO_USERNAME = "demo"
DEMO_PASSWORD = "demopassword"

TRANSCRIPTS = [
    "hello? hello hello?",
    "the quick brown fox jumps over the lazy dog",
    "sphinx of black quartz judge my vow",
    "can you hear me? can you see me?",
    "5",
]

SOUNDS = [
    "Speech",
    "Music",
    "Piano",
    "Run",
    "Cough",
    "Creak",
    "Cacophony",
]


def build_fake_recordings(count=20, owner_id=DEMO_USERNAME):
    """Build fake finished recordings spread over the last two weeks"""
    now = datetime.now(timezone.utc)
    docs = []
    for i in range(count):
        avg = random.uniform(-45, 40)
        docs.append(
            {
                "seeded": True,  # Only seeded entries are overwritten when re-running this program
                "owner_id": owner_id,
                "created_at": now - timedelta(days=random.randint(0, 14)),
                "status": "done",
                "audio_path": f"/data/audio/seed_{i}.webm",
                "mode": "free",
                "transcript": random.choice(TRANSCRIPTS),
                "stats": {
                    "duration_sec": round(random.uniform(3, 300), 1),
                    "avg_loudness_db": round(avg, 1),
                    "max_loudness_db": round(avg + random.uniform(10, 25), 1),
                    "min_loudness_db": round(avg - random.uniform(10, 25), 1),
                },
                "sounds": [
                    {
                        "name": name,
                        "score": round(random.uniform(0, 1), 2),
                    }
                    for name in random.sample(SOUNDS, 3)
                ],
            }
        )
    return docs


def main():
    """Create the demo account if needed, then replace old seed data"""
    create_account(DEMO_USERNAME, generate_password_hash(DEMO_PASSWORD))
    collection = get_db()[COLLECTION]
    collection.delete_many({"seeded": True})
    docs = build_fake_recordings()
    collection.insert_many(docs)
    print(f"Inserted {len(docs)} fake recordings for '{DEMO_USERNAME}'.")


if __name__ == "__main__":
    main()
