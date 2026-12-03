"""DuckDB store: schema, migrations, inserts, sync state."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import duckdb
import pyarrow as pa

from rewind.ingest.parse import COLUMNS, ListenRow

MIGRATIONS: dict[int, list[str]] = {
    1: [
        """
        CREATE TABLE listens (
            id                TEXT PRIMARY KEY,
            listened_at       TIMESTAMP NOT NULL,   -- UTC
            track_name        TEXT NOT NULL,
            artist_name       TEXT NOT NULL,
            release_name      TEXT,
            recording_mbid    TEXT,
            artist_mbids      TEXT[],
            release_mbid      TEXT,
            duration_ms       INTEGER,
            origin            TEXT NOT NULL,
            submission_client TEXT,
            music_service     TEXT,
            media_player      TEXT,
            ingest_source     TEXT NOT NULL,
            artist_key        TEXT NOT NULL,
            track_key         TEXT NOT NULL,
            release_key       TEXT,
            raw               JSON,
            is_duplicate      BOOLEAN NOT NULL DEFAULT false,
            duplicate_of      TEXT
        )
        """,
        "CREATE INDEX listens_ts ON listens(listened_at)",
        "CREATE TABLE sync_state (key TEXT PRIMARY KEY, value TEXT)",
    ],
}

_ARROW_SCHEMA = pa.schema(
    [
        ("id", pa.string()),
        ("listened_at", pa.timestamp("us")),
        ("track_name", pa.string()),
        ("artist_name", pa.string()),
        ("release_name", pa.string()),
        ("recording_mbid", pa.string()),
        ("artist_mbids", pa.list_(pa.string())),
        ("release_mbid", pa.string()),
        ("duration_ms", pa.int32()),
        ("origin", pa.string()),
        ("submission_client", pa.string()),
        ("music_service", pa.string()),
        ("media_player", pa.string()),
        ("ingest_source", pa.string()),
        ("artist_key", pa.string()),
        ("track_key", pa.string()),
        ("release_key", pa.string()),
        ("raw", pa.string()),
    ]
)
assert _ARROW_SCHEMA.names == COLUMNS


class Store:
    def __init__(self, path: Path | str):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.con = duckdb.connect(str(path))
        self._migrate()

    def _migrate(self) -> None:
        self.con.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER)")
        row = self.con.execute("SELECT max(version) FROM schema_version").fetchall()[0]
        current = row[0] or 0
        for version in sorted(v for v in MIGRATIONS if v > current):
            self.con.execute("BEGIN")
            for stmt in MIGRATIONS[version]:
                self.con.execute(stmt)
            self.con.execute("INSERT INTO schema_version VALUES (?)", [version])
            self.con.execute("COMMIT")

    def close(self) -> None:
        self.con.close()

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # -- listens -----------------------------------------------------------------
    def count(self, include_duplicates: bool = True) -> int:
        where = "" if include_duplicates else "WHERE NOT is_duplicate"
        return self.con.execute(f"SELECT count(*) FROM listens {where}").fetchall()[0][0]

    def insert(self, rows: Iterable[ListenRow]) -> int:
        """Insert rows, ignoring ids already stored. Returns the number of new rows."""
        rows = list(rows)
        if not rows:
            return 0
        table = pa.Table.from_pydict(
            {c: [getattr(r, c) for r in rows] for c in COLUMNS}, schema=_ARROW_SCHEMA
        )
        before = self.count()
        cols = ", ".join(COLUMNS)
        select = ", ".join("raw::JSON" if c == "raw" else c for c in COLUMNS)
        self.con.register("incoming", table)
        try:
            # Ids can repeat inside one batch too (API page overlap), so keep the first.
            self.con.execute(
                f"INSERT OR IGNORE INTO listens ({cols}) "
                f"SELECT {select} FROM incoming QUALIFY row_number() OVER (PARTITION BY id) = 1"
            )
        finally:
            self.con.unregister("incoming")
        return self.count() - before

    def newest_ts(self) -> int | None:
        v = self.con.execute("SELECT epoch(max(listened_at))::BIGINT FROM listens").fetchall()[0][0]
        return v

    # -- state -------------------------------------------------------------------
    def get_state(self, key: str) -> str | None:
        rows = self.con.execute("SELECT value FROM sync_state WHERE key = ?", [key]).fetchall()
        return rows[0][0] if rows else None

    def set_state(self, key: str, value) -> None:
        self.con.execute(
            "INSERT OR REPLACE INTO sync_state VALUES (?, ?)", [key, None if value is None else str(value)]
        )
