# AccuKnox – AI Security Engineer Trainee Assignment

**Candidate:** Deep Jatinbhai Patel

## Assignment 1 – Python & Databases
| # | Task | Folder |
|---|---|---|
| 1 | API data retrieval and storage (books → SQLite) | [`assignment1/1_books_api`](assignment1/1_books_api) |
| 2 | Data processing and visualization (scores → average → bar chart) | [`assignment1/2_student_scores`](assignment1/2_student_scores) |
| 3 | CSV data import to a database (users → SQLite) | [`assignment1/3_csv_to_sqlite`](assignment1/3_csv_to_sqlite) |
| 4 | Most complex Python code | _link to be added_ |
| 5 | Most complex database code | _link to be added_ |

Each folder has its own README with how to run it, design notes and **assumptions**.

## Assignment 2 – LLM / AI questions
[`assignment2/answers.md`](assignment2/answers.md): self-rating, LLM chatbot architecture, vector databases (with a worked choice for a defined problem).

## Assignment 3 – Project I'm proud of
**[RAG Guard](https://github.com/Dp28904/rag-guard)**: a RAG chatbot with layered defenses against prompt injection, indirect injection through poisoned documents, and sensitive data leakage, evaluated against a real open-source LLM.

## Setup
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run all tests
```bash
for d in assignment1/*/; do (cd "$d" && python -m pytest -q); done
```

## Common practices across tasks
- Small, testable functions plus a command-line entry point (`argparse`)
- **Parameterized SQL** everywhere (no SQL injection), with tests that prove it
- Input validation: bad records are skipped and logged, not crashed on
- Timeouts and clear error messages for network calls
- Idempotent: re-running a script never creates duplicate data
