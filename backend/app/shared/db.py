"""Single Postgres engine getter, shared across features that need
the relational DB (currently: auth; adaptive_aptitude has its own
copy in data/db_loader.py — safe to dedupe later, not touched here)."""
from __future__ import annotations

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()

PG_HOST = os.environ.get("POSTGRES_HOST", "localhost")
PG_PORT = os.environ.get("POSTGRES_PORT", "5432")
PG_USER = os.environ.get("POSTGRES_USER", "adaptive_user")
PG_PASSWORD = os.environ.get("POSTGRES_PASSWORD", "adaptive_pass")
PG_DB = os.environ.get("POSTGRES_DB", "adaptive_aptitude")

_engine = None
_schema_applied = False
logger = logging.getLogger(__name__)

_DB_DIR = (
    Path(__file__).resolve().parents[1] / "features" / "adaptive_aptitude" / "db"
)
AUTH_SCHEMA = _DB_DIR / "schema_auth.sql"
DASHBOARD_SCHEMA = _DB_DIR / "schema_dashboard.sql"


def get_engine():
    global _engine, _schema_applied
    if _engine is None:
        url = f"postgresql+psycopg2://{PG_USER}:{PG_PASSWORD}@{PG_HOST}:{PG_PORT}/{PG_DB}"
        _engine = create_engine(url, pool_pre_ping=True)
    if not _schema_applied:
        _apply_sql_files(_engine, [AUTH_SCHEMA, DASHBOARD_SCHEMA])
        _schema_applied = True
    return _engine


def _apply_sql_files(engine, paths: list[Path]) -> None:
    for path in paths:
        if not path.exists():
            continue
        sql = path.read_text(encoding="utf-8")
        try:
            with engine.begin() as conn:
                for stmt in sql.split(";"):
                    stmt = stmt.strip()
                    if stmt:
                        conn.exec_driver_sql(stmt)
        except Exception as exc:
            logger.warning("Could not apply %s (%s)", path.name, exc)
