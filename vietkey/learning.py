"""Private, on-device bigram learning for next-word suggestions."""

from __future__ import annotations

import os
import sqlite3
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
                updated_at INTEGER NOT NULL DEFAULT (unixepoch()),
                PRIMARY KEY (previous, following)
            )
            """
        )
        return connection

    def record(self, previous: str, following: str) -> None:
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
                    INSERT INTO word_pairs(previous, following, count, updated_at)
                    VALUES (?, ?, 1, unixepoch())
                    ON CONFLICT(previous, following) DO UPDATE SET
                        count = count + 1,
                        updated_at = unixepoch()
                    """,
                    (previous_key, following_key),
                )

    def suggest(self, previous: str) -> str | None:
        previous_key = normalize_word(previous)
        if not previous_key:
            return None
        with closing(self._connect()) as connection:
            row = connection.execute(
                """
                SELECT following
                FROM word_pairs
                WHERE previous = ?
                ORDER BY count DESC, updated_at DESC, following ASC
                LIMIT 1
                """,
                (previous_key,),
            ).fetchone()
        return row[0] if row else None

    def clear(self) -> None:
        if not self.path.exists():
            return
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("DELETE FROM word_pairs")


def match_case(source: str, suggestion: str) -> str:
    if source.isupper():
        return suggestion.upper()
    if source[:1].isupper():
        return suggestion[:1].upper() + suggestion[1:]
    return suggestion
