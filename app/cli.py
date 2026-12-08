"""CLI utility for database initialization, reference seeding, and RSS ingestion."""

from __future__ import annotations

import argparse
import json

from app.database.seed_reference import seed_reference_data
from app.database.session import SessionLocal, init_db
from app.ingestion.pipeline import ingest_all_enabled_sources, process_nlp_incremental


def main() -> None:
    parser = argparse.ArgumentParser(description="CIVIC REGISTER Management CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="Initialize database schema and seed reference data.")
    sub.add_parser("ingest-once", help="Fetch enabled live RSS/API sources once and run NLP.")
    sub.add_parser("reprocess-nlp", help="Run NLP pipeline on unprocessed articles.")

    args = parser.parse_args()
    init_db()
    db = SessionLocal()
    try:
        seed_reference_data(db)
        if args.command == "init-db":
            print(json.dumps({"status": "ok", "message": "Database initialized and reference data seeded."}))
        elif args.command == "ingest-once":
            results = ingest_all_enabled_sources(db, trigger_type="cli")
            print(json.dumps({"status": "ok", "sources_processed": len(results), "results": results}, default=str))
        elif args.command == "reprocess-nlp":
            res = process_nlp_incremental(db)
            print(json.dumps({"status": "ok", **res}))
    finally:
        db.close()


if __name__ == "__main__":
    main()
