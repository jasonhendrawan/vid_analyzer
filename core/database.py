"""
Database layer for the Valorant Clip Speech Analyzer.

Manages an SQLite database with the following tables:

* **clips** – one row per video file
* **transcriptions** – speech segments tied to a clip
* **keyword_matches** – detected keyword occurrences per segment
* **transcriptions_fts** – FTS5 virtual table for full-text search

Public helpers expose all CRUD operations the Flask routes need.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import config


# ---------------------------------------------------------------------------
# Connection helpers
# ---------------------------------------------------------------------------

def _db_path() -> Path:
    """Return the resolved database file path, creating parent dirs."""
    path = Path(config.DATABASE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def get_db() -> sqlite3.Connection:
    """Open a new SQLite connection with *Row* row-factory.

    Every call returns a **fresh** connection – callers are responsible
    for closing it (prefer ``with`` blocks or try/finally).
    """
    conn = sqlite3.connect(str(_db_path()))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


# ---------------------------------------------------------------------------
# Schema initialisation
# ---------------------------------------------------------------------------

_SCHEMA_SQL = """
-- Main clips table
CREATE TABLE IF NOT EXISTS clips (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    filename        TEXT    NOT NULL,
    file_path       TEXT    NOT NULL UNIQUE,
    duration_seconds REAL,
    status          TEXT    NOT NULL DEFAULT 'pending'
                        CHECK (status IN ('pending', 'processing', 'completed', 'failed')),
    processed_at    TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Transcription segments
CREATE TABLE IF NOT EXISTS transcriptions (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    clip_id   INTEGER NOT NULL REFERENCES clips(id) ON DELETE CASCADE,
    start_time REAL   NOT NULL,
    end_time   REAL   NOT NULL,
    text       TEXT   NOT NULL
);

-- Keyword match records
CREATE TABLE IF NOT EXISTS keyword_matches (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    clip_id    INTEGER NOT NULL REFERENCES clips(id) ON DELETE CASCADE,
    keyword    TEXT    NOT NULL,
    count      INTEGER NOT NULL DEFAULT 0,
    segment_id INTEGER REFERENCES transcriptions(id) ON DELETE SET NULL
);

-- FTS5 virtual table for full-text search on transcription text
CREATE VIRTUAL TABLE IF NOT EXISTS transcriptions_fts
    USING fts5(text, content='transcriptions', content_rowid='id');

-- Triggers to keep the FTS index in sync automatically
CREATE TRIGGER IF NOT EXISTS trg_transcriptions_ai AFTER INSERT ON transcriptions
BEGIN
    INSERT INTO transcriptions_fts(rowid, text) VALUES (new.id, new.text);
END;

CREATE TRIGGER IF NOT EXISTS trg_transcriptions_ad AFTER DELETE ON transcriptions
BEGIN
    INSERT INTO transcriptions_fts(transcriptions_fts, rowid, text)
        VALUES ('delete', old.id, old.text);
END;

CREATE TRIGGER IF NOT EXISTS trg_transcriptions_au AFTER UPDATE ON transcriptions
BEGIN
    INSERT INTO transcriptions_fts(transcriptions_fts, rowid, text)
        VALUES ('delete', old.id, old.text);
    INSERT INTO transcriptions_fts(rowid, text) VALUES (new.id, new.text);
END;
"""


def init_db() -> None:
    """Create all tables, virtual tables, and triggers if they don't exist."""
    conn = get_db()
    try:
        conn.executescript(_SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Clip CRUD
# ---------------------------------------------------------------------------

def add_clip(filename: str, file_path: str, duration: Optional[float] = None) -> int:
    """Insert a new clip row and return its ``id``.

    Parameters
    ----------
    filename:
        Base name of the video file (e.g. ``"ace.mp4"``).
    file_path:
        Absolute or relative path to the video on disk.
    duration:
        Duration in seconds (may be *None* if unknown at insert time).

    Returns
    -------
    int
        The auto-generated row id.
    """
    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO clips (filename, file_path, duration_seconds) VALUES (?, ?, ?)",
            (filename, file_path, duration),
        )
        conn.commit()
        return cur.lastrowid  # type: ignore[return-value]
    finally:
        conn.close()


def update_clip_status(clip_id: int, status: str) -> None:
    """Update the processing status of a clip.

    If *status* is ``'completed'``, ``processed_at`` is set to ``now()``.
    """
    conn = get_db()
    try:
        processed_at = (
            datetime.now(timezone.utc).isoformat()
            if status == "completed"
            else None
        )
        conn.execute(
            """
            UPDATE clips
               SET status = ?,
                   processed_at = COALESCE(?, processed_at)
             WHERE id = ?
            """,
            (status, processed_at, clip_id),
        )
        conn.commit()
    finally:
        conn.close()


def get_clips(
    status: Optional[str] = None,
    keyword: Optional[str] = None,
    search: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Return clips matching optional filters.

    Parameters
    ----------
    status:
        Filter by processing status (e.g. ``'completed'``).
    keyword:
        Filter to clips that have at least one match for this keyword.
    search:
        Full-text search query run against transcription text.
    """
    conn = get_db()
    try:
        clauses: list[str] = []
        params: list[Any] = []

        base = "SELECT DISTINCT c.* FROM clips c"
        joins: list[str] = []

        if keyword:
            joins.append(
                " JOIN keyword_matches km ON km.clip_id = c.id"
            )
            clauses.append("km.keyword = ?")
            params.append(keyword.lower())

        if search:
            joins.append(
                " JOIN transcriptions t ON t.clip_id = c.id"
                " JOIN transcriptions_fts fts ON fts.rowid = t.id"
            )
            clauses.append("transcriptions_fts MATCH ?")
            params.append(search)

        if status:
            clauses.append("c.status = ?")
            params.append(status)

        query = base + "".join(joins)
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY c.created_at DESC"

        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_clip(clip_id: int) -> Optional[dict[str, Any]]:
    """Return a single clip with its transcriptions and keyword matches.

    The returned dict contains extra keys ``transcriptions`` and
    ``keyword_matches``, each a list of dicts.  Returns *None* when
    the clip does not exist.
    """
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM clips WHERE id = ?", (clip_id,)).fetchone()
        if row is None:
            return None

        clip = dict(row)

        transcriptions = conn.execute(
            "SELECT * FROM transcriptions WHERE clip_id = ? ORDER BY start_time",
            (clip_id,),
        ).fetchall()
        clip["transcriptions"] = [dict(t) for t in transcriptions]

        matches = conn.execute(
            "SELECT * FROM keyword_matches WHERE clip_id = ?",
            (clip_id,),
        ).fetchall()
        clip["keyword_matches"] = [dict(m) for m in matches]

        return clip
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Transcription / keyword helpers
# ---------------------------------------------------------------------------

def add_transcription(
    clip_id: int,
    start_time: float,
    end_time: float,
    text: str,
) -> int:
    """Insert a transcription segment and return its ``id``."""
    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO transcriptions (clip_id, start_time, end_time, text) VALUES (?, ?, ?, ?)",
            (clip_id, start_time, end_time, text),
        )
        conn.commit()
        return cur.lastrowid  # type: ignore[return-value]
    finally:
        conn.close()


def add_keyword_match(
    clip_id: int,
    keyword: str,
    count: int,
    segment_id: Optional[int] = None,
) -> int:
    """Insert a keyword match record and return its ``id``."""
    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO keyword_matches (clip_id, keyword, count, segment_id) VALUES (?, ?, ?, ?)",
            (clip_id, keyword, count, segment_id),
        )
        conn.commit()
        return cur.lastrowid  # type: ignore[return-value]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Aggregation / stats
# ---------------------------------------------------------------------------

def get_keyword_stats() -> list[dict[str, Any]]:
    """Return aggregated keyword counts across all clips.

    Each dict has ``keyword`` and ``total_count`` keys.
    """
    conn = get_db()
    try:
        rows = conn.execute(
            """
            SELECT keyword, SUM(count) AS total_count
              FROM keyword_matches
             GROUP BY keyword
             ORDER BY total_count DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_word_frequencies(limit: int = 50) -> list[dict[str, Any]]:
    """Return the *limit* most-frequent words across all transcriptions.

    Words are lowered and split on whitespace; no stopword filtering is
    done here (the caller should filter if desired).
    """
    conn = get_db()
    try:
        rows = conn.execute("SELECT text FROM transcriptions").fetchall()
        freq: dict[str, int] = {}
        for row in rows:
            for word in row["text"].lower().split():
                # Strip basic punctuation
                cleaned = word.strip(".,!?;:\"'()-[]{}").strip()
                if cleaned:
                    freq[cleaned] = freq.get(cleaned, 0) + 1

        sorted_words = sorted(freq.items(), key=lambda kv: kv[1], reverse=True)[:limit]
        return [{"word": w, "count": c} for w, c in sorted_words]
    finally:
        conn.close()


def get_processing_progress() -> dict[str, int]:
    """Return a summary of clip processing progress.

    Returns
    -------
    dict
        ``{"total": int, "completed": int, "failed": int, "pending": int,
        "processing": int}``
    """
    conn = get_db()
    try:
        row = conn.execute(
            """
            SELECT
                COUNT(*)                                    AS total,
                SUM(CASE WHEN status = 'completed'  THEN 1 ELSE 0 END) AS completed,
                SUM(CASE WHEN status = 'failed'     THEN 1 ELSE 0 END) AS failed,
                SUM(CASE WHEN status = 'pending'    THEN 1 ELSE 0 END) AS pending,
                SUM(CASE WHEN status = 'processing' THEN 1 ELSE 0 END) AS processing
              FROM clips
            """
        ).fetchone()
        return dict(row)  # type: ignore[arg-type]
    finally:
        conn.close()
