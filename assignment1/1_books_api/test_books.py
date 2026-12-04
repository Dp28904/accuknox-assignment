import sqlite3
from unittest.mock import MagicMock, patch

import pytest
import requests

import books


def make_conn():
    conn = sqlite3.connect(":memory:")
    books.init_db(conn)
    return conn


def test_parse_book_handles_missing_author_and_year():
    book = books.parse_book({"key": "/works/OL1W", "title": "Some Book"})
    assert book == {
        "ol_key": "/works/OL1W",
        "title": "Some Book",
        "author": "Unknown",
        "publish_year": None,
    }


def test_parse_book_joins_multiple_authors():
    book = books.parse_book(
        {"key": "/works/OL2W", "title": "T", "author_name": ["A", "B"], "first_publish_year": 2001}
    )
    assert book["author"] == "A, B"
    assert book["publish_year"] == 2001


def test_parse_book_rejects_record_without_title():
    assert books.parse_book({"key": "/works/OL3W", "title": "  "}) is None


def test_save_books_skips_duplicates():
    conn = make_conn()
    data = [
        {"ol_key": "/works/OL1W", "title": "A", "author": "X", "publish_year": 2000},
        {"ol_key": "/works/OL2W", "title": "B", "author": "Y", "publish_year": None},
    ]
    assert books.save_books(conn, data) == 2
    assert books.save_books(conn, data) == 0  # second run inserts nothing
    assert len(books.get_books(conn)) == 2


def test_save_books_stores_sql_like_text_safely():
    conn = make_conn()
    evil = "x'); DROP TABLE books; --"
    books.save_books(conn, [{"ol_key": "/works/OL9W", "title": evil, "author": "Z", "publish_year": 1}])
    rows = books.get_books(conn)
    assert rows[0]["title"] == evil  # stored as plain text, table still exists


def test_fetch_books_parses_api_response():
    fake = MagicMock()
    fake.json.return_value = {
        "docs": [
            {"key": "/works/OL1W", "title": "Good", "author_name": ["A"], "first_publish_year": 1999},
            {"key": "/works/OL2W"},  # no title -> skipped
        ]
    }
    with patch.object(books.requests, "get", return_value=fake):
        result = books.fetch_books("python", 2)
    assert [b["title"] for b in result] == ["Good"]


def test_fetch_books_wraps_network_errors():
    with patch.object(books.requests, "get", side_effect=requests.ConnectionError("down")):
        with pytest.raises(books.FetchError):
            books.fetch_books("python", 2)
