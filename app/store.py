from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


DEFAULT_DB_PATH = Path(__file__).resolve().parents[1] / "data" / "knowledge.db"
STOP_WORDS = {
    "about", "after", "also", "and", "are", "can", "could", "does", "for",
    "from", "how", "into", "its", "may", "not", "our", "please", "should",
    "that", "the", "their", "there", "this", "using", "what", "when",
    "where", "which", "with", "would", "you", "your",
}


def meaningful_tokens(text: str) -> list[str]:
    return [
        token.lower()
        for token in re.findall(r"[A-Za-z0-9]+", text)
        if len(token) > 2 and token.lower() not in STOP_WORDS
    ]


class KnowledgeStore:
    def __init__(self, path: str | Path | None = None) -> None:
        configured_path = path or os.getenv("KB_DATABASE_PATH")
        self.path = Path(configured_path) if configured_path else DEFAULT_DB_PATH
        if configured_path and not self.path.is_absolute():
            self.path = Path(__file__).resolve().parents[1] / self.path

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_url TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    lastmod TEXT NOT NULL DEFAULT '',
                    content_hash TEXT NOT NULL,
                    source_type TEXT NOT NULL DEFAULT 'web',
                    active INTEGER NOT NULL DEFAULT 1,
                    synced_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts
                    USING fts5(title, content);
                CREATE TABLE IF NOT EXISTS expert_tasks (
                    id TEXT PRIMARY KEY,
                    question TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'open',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    answered_at TEXT
                );
                """
            )

    def upsert_document(
        self,
        *,
        source_url: str,
        title: str,
        content: str,
        lastmod: str = "",
        source_type: str = "web",
    ) -> tuple[int, bool]:
        clean_title = " ".join(title.split())[:300] or source_url
        clean_content = " ".join(content.split())
        indexed_text = f"{clean_title}\n{clean_content}"
        digest = hashlib.sha256(indexed_text.encode("utf-8")).hexdigest()

        with self._connect() as connection:
            existing = connection.execute(
                "SELECT id, content_hash FROM documents WHERE source_url = ?",
                (source_url,),
            ).fetchone()

            if existing is None:
                cursor = connection.execute(
                    """
                    INSERT INTO documents
                        (source_url, title, content, lastmod, content_hash, source_type)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (source_url, clean_title, clean_content, lastmod, digest, source_type),
                )
                document_id = int(cursor.lastrowid)
                changed = True
            else:
                document_id = int(existing["id"])
                changed = existing["content_hash"] != digest
                connection.execute(
                    """
                    UPDATE documents
                    SET title = ?, content = ?, lastmod = ?, content_hash = ?,
                        source_type = ?, active = 1, synced_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (clean_title, clean_content, lastmod, digest, source_type, document_id),
                )
                if changed:
                    connection.execute(
                        "DELETE FROM documents_fts WHERE rowid = ?", (document_id,)
                    )

            if changed:
                connection.execute(
                    "INSERT INTO documents_fts (rowid, title, content) VALUES (?, ?, ?)",
                    (document_id, clean_title, clean_content),
                )

            return document_id, changed

    def get_document(self, source_url: str) -> dict | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, title, lastmod, content_hash, active
                FROM documents WHERE source_url = ?
                """,
                (source_url,),
            ).fetchone()
        return dict(row) if row else None

    def search(self, query: str, limit: int = 5) -> list[dict]:
        terms = list(dict.fromkeys(meaningful_tokens(query)))
        if not terms:
            return []
        match_query = " OR ".join(f'"{term}"' for term in terms)

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT d.id, d.title, d.source_url, d.content, d.source_type,
                       bm25(documents_fts) AS rank
                FROM documents_fts
                JOIN documents AS d ON d.id = documents_fts.rowid
                WHERE documents_fts MATCH ? AND d.active = 1
                ORDER BY rank ASC
                LIMIT ?
                """,
                (match_query, limit),
            ).fetchall()

        results = []
        query_terms = set(terms)
        for row in rows:
            document = dict(row)
            document_terms = set(meaningful_tokens(
                f"{document['title']} {document['content']}"
            ))
            document["overlap"] = len(query_terms & document_terms)
            document["coverage"] = document["overlap"] / len(query_terms)
            results.append(document)
        return results

    def deactivate_missing_web_documents(self, current_urls: set[str]) -> int:
        with self._connect() as connection:
            if current_urls:
                placeholders = ",".join("?" for _ in current_urls)
                cursor = connection.execute(
                    f"""
                    UPDATE documents SET active = 0
                    WHERE source_type = 'web' AND source_url NOT IN ({placeholders})
                    """,
                    tuple(current_urls),
                )
            else:
                cursor = connection.execute(
                    "UPDATE documents SET active = 0 WHERE source_type = 'web'"
                )
            return cursor.rowcount

    def create_expert_task(self, question: str) -> str:
        task_id = str(uuid.uuid4())
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO expert_tasks (id, question) VALUES (?, ?)",
                (task_id, question.strip()),
            )
        return task_id

    def answer_expert_task(self, task_id: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE expert_tasks SET status = 'answered', answered_at = CURRENT_TIMESTAMP
                WHERE id = ? AND status = 'open'
                """,
                (task_id,),
            )
            return cursor.rowcount == 1

    def save_expert_answer(
        self, question: str, answer: str, task_id: str | None = None
    ) -> None:
        source_url = f"expert://{uuid.uuid4()}"
        title = f"Human expert answer: {question[:100]}"
        content = f"Question: {question}\nExpert answer: {answer}"
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()

        with self._connect() as connection:
            if task_id:
                task = connection.execute(
                    "SELECT id FROM expert_tasks WHERE id = ? AND status = 'open'",
                    (task_id,),
                ).fetchone()
                if task is None:
                    raise KeyError(task_id)

            cursor = connection.execute(
                """
                INSERT INTO documents
                    (source_url, title, content, content_hash, source_type)
                VALUES (?, ?, ?, ?, 'expert')
                """,
                (source_url, title, content, digest),
            )
            document_id = int(cursor.lastrowid)
            connection.execute(
                "INSERT INTO documents_fts (rowid, title, content) VALUES (?, ?, ?)",
                (document_id, title, content),
            )
            if task_id:
                connection.execute(
                    """
                    UPDATE expert_tasks SET status = 'answered',
                        answered_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND status = 'open'
                    """,
                    (task_id,),
                )

    def open_expert_tasks(self, limit: int = 50) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, question, created_at
                FROM expert_tasks WHERE status = 'open'
                ORDER BY created_at DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def stats(self) -> dict[str, int]:
        with self._connect() as connection:
            document_count = connection.execute(
                "SELECT COUNT(*) FROM documents WHERE active = 1"
            ).fetchone()[0]
            task_count = connection.execute(
                "SELECT COUNT(*) FROM expert_tasks WHERE status = 'open'"
            ).fetchone()[0]
        return {"active_articles": document_count, "open_expert_tasks": task_count}
