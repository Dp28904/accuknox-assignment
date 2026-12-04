# Task 3 – CSV Data Import to a Database

Reads users (name, email) from a CSV file, validates them, and inserts them into SQLite.

## How to run
```bash
python import_users.py data/users.csv                # creates users.db
python import_users.py data/users.csv --db my.db
pytest
```

## Example output (with the sample file)
```
INFO: Line 11: email diya.patel@example.com already exists, skipped
WARNING: Line 8 rejected: invalid email 'not-an-email'
WARNING: Line 9 rejected: missing name
WARNING: Line 10 rejected: missing email

Import finished: 7 inserted, 1 duplicates skipped, 3 rejected. Users in database: 7.
```

## Validation rules
| Check | Behaviour |
|---|---|
| Missing `name` or `email` column | Stops with a clear error (nothing is imported) |
| Empty name or email | Row rejected and logged with its line number |
| Invalid email format | Row rejected |
| Extra spaces | Trimmed (`"  Isha   Joshi "` → `"Isha Joshi"`) |
| Email case | Stored in lowercase, so `A@X.com` and `a@x.com` count as the same user |
| Duplicate email (in the file or already in the DB) | Skipped, not overwritten |

## Assumptions
- **Email is the unique identifier** for a user (`UNIQUE` constraint). If the same email appears twice, the first one wins.
- Bad rows are **skipped and reported**, not fatal: one typo shouldn't block importing the rest of the file.
- Email validation is a practical format check (`name@domain.tld`), not full RFC 5322 validation, and does not verify the address exists.
- Header names are case-insensitive, and files saved by Excel (UTF-8 with BOM) are supported.
- The sample `data/users.csv` deliberately includes bad rows, a duplicate, and a SQL-injection-style name to demonstrate each rule.

## Security & reliability notes
- **Parameterized queries** only: the row `Robert'); DROP TABLE users;--` is stored as a normal name (covered by a test).
- All inserts run in **one transaction**.
- Re-running the import is **safe**: it inserts nothing new.
