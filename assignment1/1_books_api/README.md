# Task 1 – API Data Retrieval and Storage

Fetches books from a REST API, stores them in a local SQLite database, and displays them as a table.

## How to run
```bash
pip install -r ../../requirements.txt
python books.py                                  # default: query "python", 20 books
python books.py --query "security" --limit 30 --db books.db
pytest                                           # run tests
```

## Example output
```
INFO: Fetched 5 books, inserted 5 new, 0 already existed. 5 books in database.
| Title                    | Author                   |   Year |
|--------------------------|--------------------------|--------|
| Fluent Python            | Luciano Ramalho          |   2015 |
| Black Hat Python         | Justin Seitz, Tim Arnold |   2014 |
```

## Design
| Function | Responsibility |
|---|---|
| `fetch_books` | Calls the API with a timeout, handles network/JSON errors |
| `parse_book` | Cleans one record, handles missing fields |
| `init_db` / `save_books` / `get_books` | SQLite schema, insert, read |
| `display_books` | Prints the table |

## Assumptions
- **API:** Open Library Search API (`https://openlibrary.org/search.json`) — free, no API key needed.
- **Unique ID:** Open Library's work `key` (e.g. `/works/OL123W`) identifies a book, so re-running the script does not create duplicates (`UNIQUE` + `INSERT OR IGNORE`).
- **Multiple authors** are stored as one comma-separated string; missing author is stored as `"Unknown"`.
- **Publication year** uses `first_publish_year`; if missing, it is stored as `NULL`.
- Records without a title or key are skipped and logged.
- `--limit` is capped at 100 to stay polite to a public API.

## Security & reliability notes
- All SQL uses **parameterized queries**, so data from the API can't be executed as SQL (covered by a test).
- Requests have a **10s timeout**; network and invalid-JSON errors exit cleanly with a message.
- Inserts run in a **transaction** (`with conn:`), so a failure doesn't leave partial data.
