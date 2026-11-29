"""The owner's Postgres: database `running`, schema `mrhof`, typed columns (the owner's decision of 2026-11-29).

Settings come from the environment, then this repository's `.env`, then the SportsAnalytics `.env` on the same PC
(`PS_DB_HOST`, `PS_DB_PORT`, `PS_DB_USER`, `PS_DB_PASS`), so one set of settings serves every project.

    connect()                a connection to `running` (created on first use, from template0, UTF8)
    ensure_schema(conn)      runs schema.sql (CREATE IF NOT EXISTS only; nothing is ever dropped)
"""

from __future__ import annotations

import os
from pathlib import Path

import psycopg2
from psycopg2 import sql

from mrhof.paths import ROOT

DBNAME = "running"
SCHEMA = "mrhof"
ENV_FILES = (ROOT / ".env", Path(r"C:\dev\SportsAnalytics\.env"))


def _read_env(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def settings() -> dict:
    env: dict[str, str] = {}
    for p in reversed(ENV_FILES):          # the repository's own file wins over SportsAnalytics'
        env.update(_read_env(p))
    env.update({k: v for k, v in os.environ.items() if k.startswith("PS_DB_")})
    return {
        "host": env.get("PS_DB_HOST", "localhost"),
        "port": env.get("PS_DB_PORT", "5432"),
        "user": env.get("PS_DB_USER", "rich"),
        "password": env.get("PS_DB_PASS", ""),
    }


def ensure_database(timeout: int = 8) -> bool:
    """CREATE DATABASE running when it is missing. True when it was created this call."""
    admin = psycopg2.connect(dbname="postgres", connect_timeout=timeout, **settings())
    admin.autocommit = True
    try:
        cur = admin.cursor()
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DBNAME,))
        if cur.fetchone():
            return False
        cur.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0 ENCODING 'UTF8'").format(sql.Identifier(DBNAME)))
        return True
    finally:
        admin.close()


def connect(timeout: int = 8):
    ensure_database(timeout)
    return psycopg2.connect(dbname=DBNAME, connect_timeout=timeout, **settings())


def ensure_schema(conn) -> None:
    ddl = (ROOT / "mrhof" / "schema.sql").read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(ddl)
    conn.commit()
