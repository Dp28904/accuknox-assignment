"""Task 1: fetch books from a REST API, store them in SQLite, and display them.

Data source: Open Library Search API (free, no API key).
Run:  python books.py --query "python" --limit 20
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
import sys
from datetime import datetime, timezone

import requests
from tabulate import tabulate

API_URL = "https://openlibrary.org/search.json"
REQUEST_TIMEOUT_SECONDS = 10
DEFAULT_DB_PATH = "books.db"

logger = logging.getLogger("books")


class FetchError(Exception):
    """Raised when the books API cannot be reached or returns bad data."""


def parse_book(raw: dict) -> dict | None:
    """Convert one raw API record into a clean book dict.

    Returns None for records that cannot be stored (no title or no ID).
    """
    title = (raw.get("title") or "").strip()
    key = raw.get("key")
    if not title or not key:
        return None

    authors = raw.get("author_name") or []
    author = ", ".join(a.strip() for a in authors if a and a.strip()) or "Unknown"

    year = raw.get("first_publish_year")
    if not isinstance(year, int):
        year = None

    return {"ol_key": key, "title": title, "author": author, "publish_year": year}


def fetch_books(query: str, limit: int) -> list[dict]:
    """Fetch books matching `query` from the Open Library API."""
    try:
        response = requests.get(
            API_URL,
            params={"q": query, "limit": limit, "fields": "key,title,author_name,first_publish_year"},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        raise FetchError(f"Could not fetch books from API: {exc}") from exc
    except ValueError as exc:  # response body was not valid JSON
        raise FetchError("API returned invalid JSON") from exc

    docs = payload.get("docs")
    if not isinstance(docs, list):
        raise FetchError("Unexpected API response: 'docs' list missing")

    books = []
    for raw in docs:
        book = parse_book(raw) if isinstance(raw, dict) else None
        if book is None:
            logger.warning("Skipping invalid record: %r", raw)
            continue
        books.append(book)
    return books


def init_db(conn: sqlite3.Connection) -> None:
    """Create the books table if it does not exist yet."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS books (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            ol_key       TEXT    NOT NULL UNIQUE,
            title        TEXT    NOT NULL,
            author       TEXT    NOT NULL,
            publish_year INTEGER,
            fetched_at   TEXT    NOT NULL
        )
        """
    )


def save_books(conn: sqlite3.Connection, books: list[dict]) -> int:
    """Insert books, skipping ones already stored. Returns the number inserted.

    Uses parameterized queries (? placeholders), so API data can never be
    executed as SQL.
    """
    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = [
        (b["ol_key"], b["title"], b["author"], b["publish_year"], fetched_at)
        for b in books
    ]
    before = conn.total_changes
    with conn:  # commits on success, rolls back on error
        conn.executemany(
            "INSERT OR IGNORE INTO books (ol_key, title, author, publish_year, fetched_at) "
            "VALUES (?, ?, ?, ?, ?)",
            rows,
        )
    return conn.total_changes - before


def get_books(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Return all stored books, newest publication first."""
    conn.row_factory = sqlite3.Row
    return conn.execute(
        "SELECT title, author, publish_year FROM books "
        "ORDER BY publish_year IS NULL, publish_year DESC, title"
    ).fetchall()


def display_books(books: list[sqlite3.Row]) -> None:
    """Print books as a table."""
    if not books:
        print("No books stored yet.")
        return
    table = [
        (b["title"][:60], b["author"][:40], b["publish_year"] or "-") for b in books
    ]
    print(tabulate(table, headers=["Title", "Author", "Year"], tablefmt="github"))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch books into SQLite and display them.")
    parser.add_argument("--query", default="python", help="search term (default: python)")
    parser.add_argument("--limit", type=int, default=20, help="max books to fetch, 1-100 (default: 20)")
    parser.add_argument("--db", default=DEFAULT_DB_PATH, help=f"SQLite file (default: {DEFAULT_DB_PATH})")
    args = parser.parse_args(argv)
    if not 1 <= args.limit <= 100:
        parser.error("--limit must be between 1 and 100")
    if not args.query.strip():
        parser.error("--query must not be empty")
    return args


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = parse_args(argv)

    try:
        books = fetch_books(args.query, args.limit)
    except FetchError as exc:
        logger.error("%s", exc)
        return 1

    with sqlite3.connect(args.db) as conn:
        init_db(conn)
        inserted = save_books(conn, books)
        stored = get_books(conn)

    logger.info(
        "Fetched %d books, inserted %d new, %d already existed. %d books in database.",
        len(books), inserted, len(books) - inserted, len(stored),
    )
    display_books(stored)
    return 0


if __name__ == "__main__":
    sys.exit(main())
