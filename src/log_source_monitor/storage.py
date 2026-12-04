"""SQLite storage for log source metrics and history."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from log_source_monitor.models import LogSource, VolumeRecord


_DEFAULT_DB = Path.home() / ".log-source-monitor" / "metrics.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
    name TEXT PRIMARY KEY,
    source_type TEXT NOT NULL,
    hostname TEXT NOT NULL,
    expected_interval_minutes INTEGER DEFAULT 60,
    expected_fields TEXT DEFAULT '[]',
    tags TEXT DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS volume_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    event_count INTEGER NOT NULL,
    byte_count INTEGER DEFAULT 0,
    fields_seen TEXT DEFAULT '[]',
    FOREIGN KEY (source_name) REFERENCES sources(name)
);

CREATE INDEX IF NOT EXISTS idx_volume_source_ts
    ON volume_records(source_name, timestamp);
"""


class MetricStore:
    def __init__(self, db_path: Optional[str] = None):
        path = Path(db_path) if db_path else _DEFAULT_DB
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(path))
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)

    def close(self) -> None:
        self._conn.close()

    def upsert_source(self, source: LogSource) -> None:
        self._conn.execute(
            """INSERT INTO sources (name, source_type, hostname,
               expected_interval_minutes, expected_fields, tags)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(name) DO UPDATE SET
               source_type=excluded.source_type,
               hostname=excluded.hostname,
               expected_interval_minutes=excluded.expected_interval_minutes,
               expected_fields=excluded.expected_fields,
               tags=excluded.tags""",
            (
                source.name,
                source.source_type,
                source.hostname,
                source.expected_interval_minutes,
                json.dumps(source.expected_fields),
                json.dumps(source.tags),
            ),
        )
        self._conn.commit()

    def get_sources(self) -> list[LogSource]:
        rows = self._conn.execute("SELECT * FROM sources").fetchall()
        return [
            LogSource(
                name=r["name"],
                source_type=r["source_type"],
                hostname=r["hostname"],
                expected_interval_minutes=r["expected_interval_minutes"],
                expected_fields=json.loads(r["expected_fields"]),
                tags=json.loads(r["tags"]),
            )
            for r in rows
        ]

    def get_source(self, name: str) -> Optional[LogSource]:
        row = self._conn.execute(
            "SELECT * FROM sources WHERE name = ?", (name,)
        ).fetchone()
        if not row:
            return None
        return LogSource(
            name=row["name"],
            source_type=row["source_type"],
            hostname=row["hostname"],
            expected_interval_minutes=row["expected_interval_minutes"],
            expected_fields=json.loads(row["expected_fields"]),
            tags=json.loads(row["tags"]),
        )

    def add_volume_record(self, record: VolumeRecord) -> None:
        self._conn.execute(
            """INSERT INTO volume_records
               (source_name, timestamp, event_count, byte_count, fields_seen)
               VALUES (?, ?, ?, ?, ?)""",
            (
                record.source_name,
                record.timestamp.isoformat(),
                record.event_count,
                record.byte_count,
                json.dumps(record.fields_seen),
            ),
        )
        self._conn.commit()

    def get_volume_history(
        self,
        source_name: str,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None,
        limit: int = 168,
    ) -> list[VolumeRecord]:
        query = "SELECT * FROM volume_records WHERE source_name = ?"
        params: list = [source_name]
        if since:
            query += " AND timestamp >= ?"
            params.append(since.isoformat())
        if until:
            query += " AND timestamp <= ?"
            params.append(until.isoformat())
        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        rows = self._conn.execute(query, params).fetchall()
        return [
            VolumeRecord(
                source_name=r["source_name"],
                timestamp=datetime.fromisoformat(r["timestamp"]),
                event_count=r["event_count"],
                byte_count=r["byte_count"],
                fields_seen=json.loads(r["fields_seen"]),
            )
            for r in rows
        ]

    def get_latest_record(self, source_name: str) -> Optional[VolumeRecord]:
        records = self.get_volume_history(source_name, limit=1)
        return records[0] if records else None

    def count_sources(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) as cnt FROM sources").fetchone()
        return row["cnt"]

    def count_records(self, source_name: Optional[str] = None) -> int:
        if source_name:
            row = self._conn.execute(
                "SELECT COUNT(*) as cnt FROM volume_records WHERE source_name = ?",
                (source_name,),
            ).fetchone()
        else:
            row = self._conn.execute(
                "SELECT COUNT(*) as cnt FROM volume_records"
            ).fetchone()
        return row["cnt"]

    def clear_source(self, name: str) -> int:
        cur = self._conn.execute(
            "DELETE FROM volume_records WHERE source_name = ?", (name,)
        )
        self._conn.execute("DELETE FROM sources WHERE name = ?", (name,))
        self._conn.commit()
        return cur.rowcount

    def clear_all(self) -> int:
        cur = self._conn.execute("DELETE FROM volume_records")
        self._conn.execute("DELETE FROM sources")
        self._conn.commit()
        return cur.rowcount
