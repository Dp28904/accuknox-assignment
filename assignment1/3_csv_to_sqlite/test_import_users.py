import sqlite3
from pathlib import Path

import pytest

import import_users as iu


def write_csv(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "users.csv"
    path.write_text(text, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "row, reason",
    [
        ({"name": "", "email": "a@b.com"}, "missing name"),
        ({"name": "A", "email": ""}, "missing email"),
        ({"name": "A", "email": "not-an-email"}, "invalid email"),
        ({"name": "A", "email": "a b@c.com"}, "invalid email"),
    ],
)
def test_invalid_rows_are_rejected(row, reason):
    user, error = iu.validate_row(row)
    assert user is None
    assert error.startswith(reason)


def test_row_is_cleaned():
    user, _ = iu.validate_row({"name": "  Isha   Joshi ", "email": " Isha@Example.COM "})
    assert user == {"name": "Isha Joshi", "email": "isha@example.com"}


def test_import_counts_and_duplicates(tmp_path):
    path = write_csv(
        tmp_path,
        "name,email\nA,a@x.com\nB,A@X.com\nC,bad\nD,d@x.com\n",
    )
    conn = sqlite3.connect(":memory:")
    report = iu.import_csv(path, conn)
    assert (report.inserted, report.duplicates, len(report.rejected)) == (2, 1, 1)
    assert report.rejected[0][0] == 4  # line number of "C,bad"

    # running again inserts nothing new
    again = iu.import_csv(path, conn)
    assert (again.inserted, again.duplicates) == (0, 3)


def test_sql_in_csv_is_stored_as_text(tmp_path):
    path = write_csv(tmp_path, "name,email\n\"x'); DROP TABLE users;--\",x@x.com\n")
    conn = sqlite3.connect(":memory:")
    iu.import_csv(path, conn)
    assert conn.execute("SELECT name FROM users").fetchone()[0] == "x'); DROP TABLE users;--"


def test_missing_column_raises(tmp_path):
    path = write_csv(tmp_path, "full_name,mail\nA,a@x.com\n")
    with pytest.raises(iu.CsvFormatError, match="email, name"):
        iu.import_csv(path, sqlite3.connect(":memory:"))


def test_headers_are_case_insensitive_and_bom_is_handled(tmp_path):
    path = tmp_path / "users.csv"
    path.write_bytes("﻿Name, Email\nA,a@x.com\n".encode("utf-8"))
    report = iu.import_csv(path, sqlite3.connect(":memory:"))
    assert report.inserted == 1


def test_missing_file_raises(tmp_path):
    with pytest.raises(iu.CsvFormatError, match="not found"):
        iu.import_csv(tmp_path / "nope.csv", sqlite3.connect(":memory:"))
