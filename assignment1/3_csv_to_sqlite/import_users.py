"""Task 3: read users (name, email) from a CSV file and insert them into SQLite.

Run:  python import_users.py data/users.csv
      python import_users.py data/users.csv --db users.db
"""

from __future__ import annotations

import argparse
import csv
import logging
import re
import sqlite3
import sys
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_DB_PATH = "users.db"
REQUIRED_COLUMNS = {"name", "email"}
MAX_NAME_LENGTH = 100
MAX_EMAIL_LENGTH = 254  # maximum length of an email address (RFC 5321)

# Practical email check: something@something.tld, no spaces. Full RFC 5322
# validation is not worth it here; the goal is to reject obvious garbage.
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")

logger = logging.getLogger("import_users")


class CsvFormatError(Exception):
    """Raised when the CSV file is missing or has the wrong columns."""


@dataclass
class ImportReport:
    inserted: int = 0
    duplicates: int = 0
    rejected: list[tuple[int, str]] = field(default_factory=list)  # (line number, reason)


def validate_row(row: dict) -> tuple[dict | None, str | None]:
    """Clean and validate one CSV row. Returns (user, None) or (None, reason)."""
    name = " ".join((row.get("name") or "").split())  # trim and collapse spaces
    email = (row.get("email") or "").strip().lower()  # emails compared case-insensitively

    if not name:
        return None, "missing name"
    if len(name) > MAX_NAME_LENGTH:
        return None, "name too long"
    if not email:
        return None, "missing email"
    if len(email) > MAX_EMAIL_LENGTH or not EMAIL_RE.match(email):
        return None, f"invalid email {email!r}"
    return {"name": name, "email": email}, None


def read_users(path: Path) -> tuple[list[tuple[int, dict]], list[tuple[int, str]]]:
    """Read and validate the CSV. Returns (valid rows with line numbers, rejected rows)."""
    try:
        # utf-8-sig also handles files saved by Excel with a BOM
        with path.open(newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            headers = {h.strip().lower() for h in (reader.fieldnames or [])}
            missing = REQUIRED_COLUMNS - headers
            if missing:
                raise CsvFormatError(f"CSV is missing required column(s): {', '.join(sorted(missing))}")

            valid, rejected = [], []
            for row in reader:
                row = {(k or "").strip().lower(): v for k, v in row.items()}
                user, reason = validate_row(row)
                if user:
                    valid.append((reader.line_num, user))
                else:
                    rejected.append((reader.line_num, reason))
            return valid, rejected
    except FileNotFoundError as exc:
        raise CsvFormatError(f"File not found: {path}") from exc
    except (UnicodeDecodeError, csv.Error) as exc:
        raise CsvFormatError(f"Could not parse {path}: {exc}") from exc


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id         INTEGER PRIMARY KEY,
            name       TEXT NOT NULL,
            email      TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )


def insert_users(conn: sqlite3.Connection, users: list[tuple[int, dict]], report: ImportReport) -> None:
    """Insert valid users in one transaction. Existing emails are skipped, not overwritten."""
    with conn:
        for line, user in users:
            cursor = conn.execute(
                "INSERT OR IGNORE INTO users (name, email) VALUES (?, ?)",
                (user["name"], user["email"]),
            )
            if cursor.rowcount == 1:
                report.inserted += 1
            else:
                report.duplicates += 1
                logger.info("Line %d: email %s already exists, skipped", line, user["email"])


def import_csv(path: Path, conn: sqlite3.Connection) -> ImportReport:
    report = ImportReport()
    valid, report.rejected = read_users(path)
    init_db(conn)
    insert_users(conn, valid, report)
    return report


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Import users from a CSV file into SQLite.")
    parser.add_argument("csv_file", type=Path, help="CSV file with 'name' and 'email' columns")
    parser.add_argument("--db", default=DEFAULT_DB_PATH, help=f"SQLite file (default: {DEFAULT_DB_PATH})")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = parse_args(argv)

    try:
        with sqlite3.connect(args.db) as conn:
            report = import_csv(args.csv_file, conn)
            total = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    except CsvFormatError as exc:
        logger.error("%s", exc)
        return 1

    for line, reason in report.rejected:
        logger.warning("Line %d rejected: %s", line, reason)
    print(
        f"\nImport finished: {report.inserted} inserted, {report.duplicates} duplicates skipped, "
        f"{len(report.rejected)} rejected. Users in database: {total}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
