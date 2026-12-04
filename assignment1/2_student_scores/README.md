# Task 2 – Data Processing and Visualization

Fetches student test scores from an API, calculates averages, and creates a bar chart.

![Scores chart](scores_chart.png)

## How to run
```bash
pip install -r ../../requirements.txt
python scores.py                                 # fetch from the default API URL
python scores.py --url <any-json-endpoint>       # use another API with the same format
python scores.py --file data/scores.json         # offline mode
pytest
```

## What it calculates
- **Each student's average** across their valid subject scores
- **Average per subject**
- **Class average**, which is the mean of all valid individual scores

The chart shows each student's average (highest first), with the class average as a dashed line. Green bars are at or above the class average; red bars are below it.

## Assumptions
- **No public "student scores" API exists**, so I created a sample dataset (`data/scores.json`) and serve it as a JSON API through GitHub's raw file URL. The script works with any endpoint that returns the same format:
  ```json
  {"class": "...", "exam": "...", "students": [{"id": 1, "name": "...", "scores": {"Maths": 78}}]}
  ```
- Scores are on a **0–100 scale**. Values that are not numbers (e.g. `"absent"`) or are out of range (e.g. `105`) are **ignored and logged**, not treated as 0, because treating them as 0 would unfairly pull averages down.
- The class average uses every valid individual score, rather than averaging the student averages, so students with a missing score don't get extra weight.
- The sample data deliberately contains one `"absent"` value and one out-of-range value, to demonstrate the validation.

## Reliability notes
- Request timeout of 10s; network and JSON errors exit cleanly with a message.
- Matplotlib runs with the `Agg` backend, so the chart is saved to a file and the script also works on servers with no display.
