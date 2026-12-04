"""Task 2: fetch student test scores from an API, calculate averages, and plot a bar chart.

Data source: a JSON endpoint (by default, the sample dataset in this repo served by GitHub).
Run:  python scores.py
      python scores.py --url https://example.com/scores.json --output chart.png
      python scores.py --file data/scores.json        # offline mode
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # render to a file; no display window needed
import matplotlib.pyplot as plt  # noqa: E402
import requests  # noqa: E402
from tabulate import tabulate  # noqa: E402

DEFAULT_URL = (
    "https://raw.githubusercontent.com/Dp28904/accuknox-assignment/main/"
    "assignment1/2_student_scores/data/scores.json"
)
REQUEST_TIMEOUT_SECONDS = 10
MIN_SCORE, MAX_SCORE = 0, 100

logger = logging.getLogger("scores")


class DataError(Exception):
    """Raised when score data cannot be fetched or has the wrong shape."""


@dataclass
class StudentResult:
    name: str
    scores: dict[str, float]  # only valid scores

    @property
    def average(self) -> float | None:
        if not self.scores:
            return None
        return sum(self.scores.values()) / len(self.scores)


def fetch_data(url: str) -> dict:
    """Download the score dataset from the API."""
    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        raise DataError(f"Could not fetch scores from {url}: {exc}") from exc
    except ValueError as exc:
        raise DataError("API returned invalid JSON") from exc


def load_file(path: Path) -> dict:
    """Load the dataset from a local JSON file (offline mode)."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise DataError(f"Could not read {path}: {exc}") from exc


def is_valid_score(value: object) -> bool:
    """A score must be a number between 0 and 100 (bool is not a number here)."""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and MIN_SCORE <= value <= MAX_SCORE
    )


def parse_students(data: dict) -> list[StudentResult]:
    """Turn the raw dataset into StudentResults, dropping and logging invalid scores."""
    students = data.get("students") if isinstance(data, dict) else None
    if not isinstance(students, list):
        raise DataError("Unexpected data: 'students' list missing")

    results = []
    for raw in students:
        name = raw.get("name") if isinstance(raw, dict) else None
        scores = raw.get("scores") if isinstance(raw, dict) else None
        if not name or not isinstance(scores, dict):
            logger.warning("Skipping invalid student record: %r", raw)
            continue

        valid = {}
        for subject, value in scores.items():
            if is_valid_score(value):
                valid[subject] = float(value)
            else:
                logger.warning("Ignoring invalid score for %s in %s: %r", name, subject, value)
        results.append(StudentResult(name=name, scores=valid))
    return results


def class_average(results: list[StudentResult]) -> float | None:
    """Mean of all valid individual scores across all students and subjects."""
    all_scores = [s for r in results for s in r.scores.values()]
    return sum(all_scores) / len(all_scores) if all_scores else None


def subject_averages(results: list[StudentResult]) -> dict[str, float]:
    """Average score per subject, using only valid scores."""
    totals: dict[str, list[float]] = {}
    for r in results:
        for subject, score in r.scores.items():
            totals.setdefault(subject, []).append(score)
    return {subject: sum(v) / len(v) for subject, v in sorted(totals.items())}


def plot_chart(results: list[StudentResult], overall: float, title: str, output: Path) -> None:
    """Bar chart of each student's average with the class average as a dashed line."""
    ranked = sorted((r for r in results if r.average is not None), key=lambda r: r.average, reverse=True)
    names = [r.name for r in ranked]
    averages = [r.average for r in ranked]
    colors = ["#2e7d32" if a >= overall else "#c62828" for a in averages]

    fig, ax = plt.subplots(figsize=(11, 6))
    bars = ax.bar(names, averages, color=colors)
    ax.bar_label(bars, fmt="%.1f", padding=3, fontsize=9)
    ax.axhline(overall, linestyle="--", color="#1f3b73", label=f"Class average: {overall:.1f}")

    ax.set_title(title)
    ax.set_ylabel("Average score")
    ax.set_ylim(0, 105)
    ax.legend(loc="lower left")
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
    fig.tight_layout()
    fig.savefig(output, dpi=150)
    plt.close(fig)


def print_summary(results: list[StudentResult], overall: float, per_subject: dict[str, float]) -> None:
    rows = [(r.name, len(r.scores), f"{r.average:.1f}" if r.average is not None else "-") for r in results]
    print(tabulate(rows, headers=["Student", "Valid scores", "Average"], tablefmt="github"))
    print()
    print(tabulate([(s, f"{a:.1f}") for s, a in per_subject.items()], headers=["Subject", "Average"], tablefmt="github"))
    print(f"\nClass average: {overall:.2f}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch student scores, compute averages and plot a bar chart.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--url", default=DEFAULT_URL, help="JSON API endpoint (default: sample data on GitHub)")
    source.add_argument("--file", type=Path, help="read a local JSON file instead of calling the API")
    parser.add_argument("--output", type=Path, default=Path("scores_chart.png"), help="chart image path")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = parse_args(argv)

    try:
        data = load_file(args.file) if args.file else fetch_data(args.url)
        results = parse_students(data)
    except DataError as exc:
        logger.error("%s", exc)
        return 1

    overall = class_average(results)
    if overall is None:
        logger.error("No valid scores found; nothing to plot.")
        return 1

    print_summary(results, overall, subject_averages(results))
    title = f"{data.get('exam', 'Test')} results – {data.get('class', 'Class')}"
    plot_chart(results, overall, title, args.output)
    logger.info("Chart saved to %s", args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
