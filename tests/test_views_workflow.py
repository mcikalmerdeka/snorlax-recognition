"""Tests for the Workflow page helpers and rendering."""

from streamlit.testing.v1 import AppTest

from snorlax import config
from snorlax.views.workflow import (
    CONFIDENCE_GUIDE,
    PIPELINE_MERMAID,
    PIPELINE_STEPS,
    settings_rows,
)

WORKFLOW_APP = "from snorlax.views.workflow import render\nrender()"


def test_settings_rows_reflect_current_config():
    rows = settings_rows(config.DetectorConfig(min_confidence=0.55))
    assert len(rows) == 8
    assert len({row["Parameter"] for row in rows}) == 8
    assert any("0.55" in row["Current"] for row in rows)
    assert any("85–135" in row["Current"] for row in rows)


def test_settings_rows_preserves_area_step_precision():
    rows = settings_rows(config.DetectorConfig(min_blob_area_ratio=0.025))
    area_row = next(row for row in rows if row["Parameter"] == "Minimum blob area")
    assert area_row["Current"] == "0.025"


def test_mermaid_and_catalog_content():
    assert "flowchart TD" in PIPELINE_MERMAID and "Score" in PIPELINE_MERMAID
    assert len(PIPELINE_STEPS) == 10
    assert {"Step", "Purpose", "Detail"} <= set(PIPELINE_STEPS[0])
    assert len(CONFIDENCE_GUIDE) == 5


def test_workflow_renders():
    app = AppTest.from_string(WORKFLOW_APP, default_timeout=30)
    app.run()
    assert not app.exception
    headers = [header.value for header in app.subheader]
    assert "How detection works" in headers
    assert "Scoring model" in headers
    assert "Current detector settings" in headers
    assert len(app.dataframe) >= 4
