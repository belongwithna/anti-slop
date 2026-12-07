"""Optional SQLite cache for large knowledge bases.

The filesystem remains the source of truth. This cache exists for speed and for
environments that want a single queryable file; the core skill works without it.
Uses SQLite FTS5 when available, otherwise a LIKE-based fallback.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .knowledge import KnowledgeBase
from .util import now_iso


class SqliteUnavailable(RuntimeError):
    """Raised when SQLite support is missing from the Python build."""


class KnowledgeSqliteIndex:
    def __init__(self, db_path: Path | str):
        self.db_path = Path(db_path)
        try:
            self.connection = sqlite3.connect(str(self.db_path))
        except sqlite3.Error as exc:  # pragma: no cover - depends on platform
            raise SqliteUnavailable(str(exc)) from exc
        self.has_fts = self._detect_fts()

    def _detect_fts(self) -> bool:
        try:
            self.connection.execute("CREATE VIRTUAL TABLE IF NOT EXISTS _asdi_probe USING fts5(x)")
            self.connection.execute("DROP TABLE _asdi_probe")
            return True
        except sqlite3.Error:
            return False

    def close(self) -> None:
        self.connection.close()

    def rebuild(self, knowledge_root: Path | str) -> dict[str, Any]:
        kb = KnowledgeBase(knowledge_root)
        entries = kb.load_all(include_deprecated=True)
        cursor = self.connection.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS entries (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                statement TEXT NOT NULL,
                tags TEXT NOT NULL,
                confidence TEXT,
                status TEXT,
                scope TEXT,
                project TEXT,
                checksum TEXT,
                path TEXT
            )
            """
        )
        if self.has_fts:
            cursor.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS entries_fts "
                "USING fts5(id UNINDEXED, title, statement, tags, guidance)"
            )
            cursor.execute("DELETE FROM entries_fts")
        cursor.execute("DELETE FROM entries")
        for entry_id, entry in entries.items():
            cursor.execute(
                "INSERT INTO entries VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    entry_id,
                    entry.get("title", ""),
                    entry.get("category", ""),
                    entry.get("statement", ""),
                    " ".join(entry.get("tags", [])),
                    entry.get("confidence", ""),
                    entry.get("status", ""),
                    entry.get("scope", ""),
                    entry.get("project") or "",
                    entry.get("checksum", ""),
                    entry.get("_path", ""),
                ),
            )
            if self.has_fts:
                cursor.execute(
                    "INSERT INTO entries_fts VALUES (?, ?, ?, ?, ?)",
                    (
                        entry_id,
                        entry.get("title", ""),
                        entry.get("statement", ""),
                        " ".join(entry.get("tags", [])),
                        " ".join(entry.get("guidance", []) or []),
                    ),
                )
        self.connection.commit()
        return {
            "db": str(self.db_path),
            "entries": len(entries),
            "fts": self.has_fts,
            "rebuilt": now_iso(),
        }

    def search(self, query: str, limit: int = 10, category: str | None = None) -> list[dict[str, Any]]:
        cursor = self.connection.cursor()
        params: list[Any] = []
        category_clause = ""
        if category:
            category_clause = " AND e.category = ?"
            params.append(category)
        if self.has_fts and query.strip():
            sql = (
                "SELECT e.id, e.title, e.category, e.tags, e.confidence, e.statement, bm25(entries_fts) AS rank "
                "FROM entries_fts JOIN entries e ON e.id = entries_fts.id "
                "WHERE entries_fts MATCH ?" + category_clause + " ORDER BY rank LIMIT ?"
            )
            params = [query] + params + [limit]
        else:
            like = f"%{query}%"
            sql = (
                "SELECT id, title, category, tags, confidence, statement, 0 AS rank FROM entries "
                "WHERE (title LIKE ? OR statement LIKE ? OR tags LIKE ?)"
                + (" AND category = ?" if category else "")
                + " ORDER BY id LIMIT ?"
            )
            params = [like, like, like] + ([category] if category else []) + [limit]
        try:
            rows = cursor.execute(sql, params).fetchall()
        except sqlite3.Error as exc:
            raise SqliteUnavailable(f"query failed: {exc}") from exc
        return [
            {
                "id": row[0],
                "title": row[1],
                "category": row[2],
                "tags": row[3].split(),
                "confidence": row[4],
                "statement": row[5],
                "rank": row[6],
            }
            for row in rows
        ]

    def stats(self) -> dict[str, Any]:
        cursor = self.connection.cursor()
        try:
            total = cursor.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
        except sqlite3.Error:
            total = 0
        return {"db": str(self.db_path), "entries": total, "fts": self.has_fts}


def export_sqlite(knowledge_root: Path | str, db_path: Path | str) -> dict[str, Any]:
    index = KnowledgeSqliteIndex(db_path)
    try:
        return index.rebuild(knowledge_root)
    finally:
        index.close()


def dump_manifest(db_path: Path | str) -> str:
    index = KnowledgeSqliteIndex(db_path)
    try:
        return json.dumps(index.stats(), indent=2)
    finally:
        index.close()
