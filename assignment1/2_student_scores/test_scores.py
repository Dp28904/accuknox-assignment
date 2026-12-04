from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import requests

import scores

SAMPLE = {
    "students": [
        {"name": "A", "scores": {"Maths": 80, "Physics": 90}},
        {"name": "B", "scores": {"Maths": 60, "Physics": "absent"}},
        {"name": "C", "scores": {"Maths": 120}},  # out of range -> ignored
        {"scores": {"Maths": 50}},  # no name -> skipped
    ]
}


def test_invalid_scores_are_ignored():
    results = scores.parse_students(SAMPLE)
    assert [r.name for r in results] == ["A", "B", "C"]
    assert results[1].scores == {"Maths": 60.0}
    assert results[2].average is None


def test_averages():
    results = scores.parse_students(SAMPLE)
    assert results[0].average == 85.0
    # class average uses every valid score: (80 + 90 + 60) / 3
    assert scores.class_average(results) == pytest.approx(76.6667, rel=1e-4)
    assert scores.subject_averages(results) == {"Maths": 70.0, "Physics": 90.0}


def test_bool_is_not_a_score():
    assert not scores.is_valid_score(True)
    assert scores.is_valid_score(0)
    assert scores.is_valid_score(100)
    assert not scores.is_valid_score(-1)


def test_bad_shape_raises():
    with pytest.raises(scores.DataError):
        scores.parse_students({"no_students": []})


def test_fetch_wraps_network_errors():
    with patch.object(scores.requests, "get", side_effect=requests.Timeout("slow")):
        with pytest.raises(scores.DataError):
            scores.fetch_data("https://example.com")


def test_end_to_end_with_mocked_api(tmp_path: Path):
    fake = MagicMock()
    fake.json.return_value = SAMPLE
    output = tmp_path / "chart.png"
    with patch.object(scores.requests, "get", return_value=fake):
        assert scores.main(["--output", str(output)]) == 0
    assert output.exists() and output.stat().st_size > 0


def test_sample_data_file_is_valid():
    data = scores.load_file(Path(__file__).parent / "data" / "scores.json")
    assert len(scores.parse_students(data)) == 10
