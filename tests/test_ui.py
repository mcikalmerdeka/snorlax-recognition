"""Tests for pure presentation helpers (formatting, tables, scores)."""

import pytest

from snorlax import config, ui
from snorlax.detector import ScoreBreakdown


def _breakdown() -> ScoreBreakdown:
    components = {"cream": 0.8, "aspect": 0.9, "fill": 0.7, "circularity": 0.6, "border": 0.5}
    metrics = {
        "cream_ratio": 0.42,
        "aspect_ratio": 0.90,
        "fill_ratio": 0.78,
        "circularity": 0.95,
        "border_score": 0.80,
        "area_ratio": 0.1,
        "blue_ratio": 0.12,
    }
    base = sum(config.SCORING_WEIGHTS[key] * components[key] for key in components)
    return ScoreBreakdown(
        total=base,
        base_score=base,
        components=components,
        weights=dict(config.SCORING_WEIGHTS),
        metrics=metrics,
        penalties=(),
    )


def test_format_helpers():
    assert ui.format_confidence(0.6182) == "61.8%"
    assert ui.format_elapsed_ms(42.4) == "42 ms"
    assert ui.format_elapsed_ms(1450) == "1.45 s"
    assert ui.format_delta(0.318) == "+31.8 pts"
    assert ui.format_delta(-0.12) == "-12.0 pts"
    assert ui.format_delta(0.0) == "+0.0 pts"


def test_score_rows_values_and_order():
    rows = ui.score_rows(_breakdown())
    assert [row["Component"] for row in rows] == [
        "Cream center",
        "Aspect ratio",
        "Fill ratio",
        "Circularity",
        "Blue border",
    ]
    assert rows[0]["Weight"] == 0.30 and rows[0]["Score"] == 0.8
    assert rows[0]["Weighted"] == pytest.approx(0.24)
    assert "0.42" in rows[0]["Detail"] and "0.90" in rows[1]["Detail"]


def test_scoring_and_penalty_tables_match_constants():
    rows = ui.scoring_table_rows()
    assert len(rows) == 5
    assert [row["Weight"] for row in rows] == [
        config.SCORING_WEIGHTS[key]
        for key in ("cream", "aspect", "fill", "circularity", "border")
    ]
    assert any("0.70" in str(row["Full score at"]) for row in rows)
    lines = ui.penalty_lines()
    assert len(lines) == 3
    assert any("0.35" in line and "0.3" in line for line in lines)
    assert any("0.15" in line and "0.2" in line for line in lines)
    assert any("0.30" in line and "0.8" in line for line in lines)
