"""Private, on-device bigram learning for next-word suggestions."""

from __future__ import annotations

import os
import sqlite3
import time
import unicodedata
from contextlib import closing
from pathlib import Path


def learning_db_path() -> Path:
    data_home = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return data_home / "goviet" / "learning.sqlite3"


def normalize_word(word: str) -> str:
    return unicodedata.normalize("NFC", word.strip()).casefold()


class LearnedWords:
    """Store adjacent committed word pairs locally and suggest by frequency."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path is not None else learning_db_path()

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not self.path.exists():
            descriptor = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
            os.close(descriptor)
        connection = sqlite3.connect(self.path, timeout=3)
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS word_pairs (
                previous TEXT NOT NULL,
                following TEXT NOT NULL,
                count INTEGER NOT NULL DEFAULT 0,
                accepted_count INTEGER NOT NULL DEFAULT 0,
                updated_at INTEGER NOT NULL DEFAULT (unixepoch()),
                PRIMARY KEY (previous, following)
            )
            """
        )
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(word_pairs)")
        }
        if "accepted_count" not in columns:
            connection.execute(
                "ALTER TABLE word_pairs ADD COLUMN accepted_count INTEGER NOT NULL DEFAULT 0"
            )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS pending_pairs (
                previous TEXT NOT NULL,
                following TEXT NOT NULL,
                count INTEGER NOT NULL DEFAULT 0,
                accepted_count INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (previous, following)
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS suggestions (
                previous TEXT NOT NULL,
                following TEXT NOT NULL,
                source TEXT NOT NULL,
                score REAL NOT NULL DEFAULT 0.5,
                updated_at INTEGER NOT NULL DEFAULT (unixepoch()),
                PRIMARY KEY (previous, following, source)
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS api_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                purpose TEXT NOT NULL,
                model TEXT NOT NULL,
                input_tokens INTEGER NOT NULL DEFAULT 0,
                cached_input_tokens INTEGER NOT NULL DEFAULT 0,
                output_tokens INTEGER NOT NULL DEFAULT 0,
                estimated_cost_usd REAL NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL DEFAULT (unixepoch())
            )
            """
        )
        return connection

    def record(self, previous: str, following: str, *, accepted: bool = False) -> None:
        previous_key = normalize_word(previous)
        following_key = normalize_word(following)
        if (
            not previous_key
            or not following_key
            or previous_key == following_key
            or not previous_key.isalpha()
            or not following_key.isalpha()
        ):
            return

        with closing(self._connect()) as connection:
            with connection:
                connection.execute(
                    """
                    INSERT INTO word_pairs(previous, following, count, accepted_count, updated_at)
                    VALUES (?, ?, 1, ?, unixepoch())
                    ON CONFLICT(previous, following) DO UPDATE SET
                        count = count + 1,
                        accepted_count = accepted_count + excluded.accepted_count,
                        updated_at = unixepoch()
                    """,
                    (previous_key, following_key, int(accepted)),
                )
                connection.execute(
                    """
                    INSERT INTO pending_pairs(previous, following, count, accepted_count)
                    VALUES (?, ?, 1, ?)
                    ON CONFLICT(previous, following) DO UPDATE SET
                        count = count + 1,
                        accepted_count = accepted_count + excluded.accepted_count
                    """,
                    (previous_key, following_key, int(accepted)),
                )

    def learn_suggestions(
        self,
        items: list[dict[str, object]],
        *,
        source: str,
        replace_previous: set[str] | None = None,
    ) -> int:
        accepted = 0
        with closing(self._connect()) as connection:
            with connection:
                if replace_previous:
                    normalized_contexts = {
                        normalize_word(context) for context in replace_previous
                    }
                    connection.executemany(
                        "DELETE FROM suggestions WHERE source = ? AND previous = ?",
                        [(source, context) for context in normalized_contexts if context],
                    )
                for item in items:
                    previous = normalize_word(str(item.get("previous", "")))
                    following = normalize_word(str(item.get("following", "")))
                    try:
                        score = max(0.0, min(1.0, float(item.get("score", 0.5))))
                    except (TypeError, ValueError):
                        score = 0.5
                    if (
                        not previous
                        or not following
                        or not previous.isalpha()
                        or not following.isalpha()
                        or previous == following
                    ):
                        continue
                    connection.execute(
                        """
                        INSERT INTO suggestions(previous, following, source, score, updated_at)
                        VALUES (?, ?, ?, ?, unixepoch())
                        ON CONFLICT(previous, following, source) DO UPDATE SET
                            score = CASE
                                WHEN suggestions.source = 'seed'
                                THEN MAX(suggestions.score, excluded.score)
                                ELSE excluded.score
                            END,
                            updated_at = unixepoch()
                        """,
                        (previous, following, source, score),
                    )
                    accepted += 1
        return accepted

    def take_pending_batch(self, limit: int = 500) -> list[dict[str, object]]:
        """Take repeated or explicitly accepted pairs for asynchronous AI review."""
        with closing(self._connect()) as connection:
            with connection:
                rows = connection.execute(
                    """
                    SELECT previous, following, count, accepted_count
                    FROM pending_pairs
                    WHERE count >= 2 OR accepted_count > 0
                    ORDER BY count DESC, accepted_count DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                if rows:
                    connection.executemany(
                        "DELETE FROM pending_pairs WHERE previous = ? AND following = ?",
                        [(row[0], row[1]) for row in rows],
                    )
        return [
            {
                "previous": row[0],
                "following": row[1],
                "count": row[2],
                "accepted_count": row[3],
            }
            for row in rows
        ]

    def restore_pending_batch(self, items: list[dict[str, object]]) -> None:
        with closing(self._connect()) as connection:
            with connection:
                for item in items:
                    connection.execute(
                        """
                        INSERT INTO pending_pairs(previous, following, count, accepted_count)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(previous, following) DO UPDATE SET
                            count = count + excluded.count,
                            accepted_count = accepted_count + excluded.accepted_count
                        """,
                        (
                            str(item["previous"]),
                            str(item["following"]),
                            int(item["count"]),
                            int(item["accepted_count"]),
                        ),
                    )

    def pending_count(self) -> int:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT COALESCE(SUM(count), 0) FROM pending_pairs"
            ).fetchone()
        return int(row[0])

    def eligible_pending_count(self) -> int:
        """Count confirmed pair observations that are eligible for AI review."""
        with closing(self._connect()) as connection:
            row = connection.execute(
                """
                SELECT COALESCE(SUM(count), 0) FROM pending_pairs
                WHERE count >= 2 OR accepted_count > 0
                """
            ).fetchone()
        return int(row[0])

    def seed_count(self) -> int:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT COUNT(*) FROM suggestions WHERE source = 'seed'"
            ).fetchone()
        return int(row[0])

    def suggestion_pairs(self, source: str) -> list[tuple[str, str]]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                "SELECT previous, following FROM suggestions WHERE source = ?",
                (source,),
            ).fetchall()
        return [(row[0], row[1]) for row in rows]

    def suggestion_rows(self, source: str) -> list[tuple[str, str, float]]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT previous, following, score FROM suggestions
                WHERE source = ? ORDER BY score DESC, previous, following
                """,
                (source,),
            ).fetchall()
        return [(row[0], row[1], float(row[2])) for row in rows]

    def pending_pairs(self) -> list[tuple[str, str, int, int, bool]]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT previous, following, count, accepted_count,
                       (count >= 2 OR accepted_count > 0) AS eligible
                FROM pending_pairs
                ORDER BY eligible DESC, count DESC, accepted_count DESC,
                         previous, following
                """
            ).fetchall()
        return [
            (row[0], row[1], int(row[2]), int(row[3]), bool(row[4]))
            for row in rows
        ]

    def record_api_usage(
        self,
        *,
        purpose: str,
        model: str,
        input_tokens: int,
        cached_input_tokens: int,
        output_tokens: int,
        estimated_cost_usd: float,
    ) -> None:
        with closing(self._connect()) as connection:
            with connection:
                connection.execute(
                    """
                    INSERT INTO api_usage(
                        purpose, model, input_tokens, cached_input_tokens,
                        output_tokens, estimated_cost_usd
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        purpose,
                        model,
                        max(0, input_tokens),
                        max(0, min(input_tokens, cached_input_tokens)),
                        max(0, output_tokens),
                        max(0.0, estimated_cost_usd),
                    ),
                )

    def api_usage_rows(self, limit: int = 100) -> list[tuple[object, ...]]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT purpose, model, input_tokens, cached_input_tokens,
                       output_tokens, estimated_cost_usd, created_at
                FROM api_usage ORDER BY id DESC LIMIT ?
                """,
                (max(1, min(limit, 1000)),),
            ).fetchall()
        return rows

    def api_usage_totals(self) -> dict[str, tuple[int, int, int, int, float]]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT purpose, COUNT(*), SUM(input_tokens), SUM(cached_input_tokens),
                       SUM(output_tokens), SUM(estimated_cost_usd)
                FROM api_usage GROUP BY purpose
                """
            ).fetchall()
        return {
            str(row[0]): (
                int(row[1]),
                int(row[2] or 0),
                int(row[3] or 0),
                int(row[4] or 0),
                float(row[5] or 0.0),
            )
            for row in rows
        }

    def suggest(self, previous: str, *, ai_refined: bool = False) -> str | None:
        previous_key = normalize_word(previous)
        if not previous_key:
            return None
        with closing(self._connect()) as connection:
            learned = connection.execute(
                """
                SELECT following, count, accepted_count, updated_at FROM word_pairs
                WHERE previous = ? AND (
                    accepted_count > 0 OR (count >= ? AND ? = 0)
                )
                """,
                (previous_key, 3, int(ai_refined)),
            ).fetchall()
            suggestions = connection.execute(
                """
                SELECT following, MAX(score) FROM suggestions
                WHERE previous = ? GROUP BY following
                """,
                (previous_key,),
            ).fetchall()
        now = int(time.time())
        ranked: list[tuple[float, str]] = []
        for following, score in suggestions:
            ranked.append((float(score), following))
        for following, count, accepted_count, updated_at in learned:
            age_days = max(0.0, (now - int(updated_at)) / 86400.0)
            recency = max(0.0, 0.15 - age_days * 0.005)
            ranked.append(
                (
                    0.2
                    + min(int(count), 20) * 0.05
                    + min(int(accepted_count), 5) * 0.5
                    + recency,
                    following,
                )
            )
        ranked.sort(key=lambda item: (-item[0], item[1]))
        return ranked[0][1] if ranked else None

    def clear(self) -> None:
        if not self.path.exists():
            return
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("DELETE FROM word_pairs")
                connection.execute("DELETE FROM pending_pairs")
                connection.execute("DELETE FROM suggestions WHERE source != 'seed'")


def match_case(source: str, suggestion: str) -> str:
    if source.isupper():
        return suggestion.upper()
    if source[:1].isupper():
        return suggestion[:1].upper() + suggestion[1:]
    return suggestion
