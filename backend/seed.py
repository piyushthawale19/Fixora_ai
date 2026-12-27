"""CLI command to safely reset and seed Fixora operational & AI demo data."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.db.models import Base  # noqa: E402
from app.db.mongo import mongo_store  # noqa: E402
from app.db.postgres import SessionLocal, engine  # noqa: E402
from app.services.seed import reset_and_seed  # noqa: E402


def main() -> None:
    Base.metadata.create_all(bind=engine)
    mongo_store.connect()
    db = SessionLocal()
    try:
        summary = reset_and_seed(db, include_mongo=True)
        print(json.dumps(summary, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()

