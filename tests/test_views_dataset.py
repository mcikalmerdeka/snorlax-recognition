"""Tests for the Dataset view helpers and page flow."""

import pytest
from streamlit.testing.v1 import AppTest

from snorlax import config, evaluation, runtime, session
from snorlax.detector import SnorlaxDetector
from snorlax.views.dataset import rows_from_summary

DATASET_APP = "from snorlax.views.dataset import render\nrender()"


def _make_app() -> AppTest:
    return AppTest.from_string(DATASET_APP, default_timeout=60)


def test_rows_from_summary_maps_breakdown_and_none(blue_blob_with_cream, plain_gray):
    detector = SnorlaxDetector(config.DetectorConfig())
    synthetic = detector.analyze(blue_blob_with_cream)
    plain = detector.analyze(plain_gray)
    summary = evaluation.EvaluationSummary(
        folder="reference",
        config=config.DetectorConfig(),
        rows=(
            evaluation.ImageEvaluation(
                "a.png",
                "a.png",
                synthetic.detected,
                synthetic.confidence,
                synthetic.message,
                synthetic.breakdown,
                5.0,
            ),
            evaluation.ImageEvaluation(
                "b.png",
                "b.png",
                plain.detected,
                plain.confidence,
                plain.message,
                plain.breakdown,
                5.0,
            ),
        ),
        skipped=(),
        elapsed_ms=10.0,
    )
    rows = rows_from_summary(summary)
    assert rows[0]["Image"] == "a.png" and rows[0]["Detected"] is True
    assert rows[0]["Cream"] == pytest.approx(synthetic.breakdown.metrics["cream_ratio"])
    assert rows[0]["Analysis ms"] == pytest.approx(5.0)
    assert rows[1]["Aspect"] is None and rows[1]["Border"] is None


def test_dataset_renders_inventory():
    app = _make_app()
    app.run()
    assert not app.exception
    assert any(header.value == "Dataset" for header in app.subheader)
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Reference images"] in ("25", 25)
    assert metrics["Inference images"] in ("2", 2)


def test_dataset_runs_evaluation_on_inference():
    runtime.cached_evaluate_folder.clear()
    app = _make_app()
    app.session_state[session.BATCH_FOLDER] = session.FOLDER_INFERENCE
    app.run()
    assert not app.exception
    next(button for button in app.button if button.label == "Run evaluation").click().run()
    assert not app.exception
    summary = app.session_state[session.BATCH_RESULT]
    assert isinstance(summary, evaluation.EvaluationSummary)
    assert summary.folder == "inference"
    assert summary.total == 2 and summary.detected_count == 2
    assert app.dataframe


def test_dataset_stale_warning_after_settings_change():
    runtime.cached_evaluate_folder.clear()
    summary = runtime.cached_evaluate_folder("inference", config.DetectorConfig())
    app = _make_app()
    app.session_state[session.BATCH_FOLDER] = session.FOLDER_INFERENCE
    app.session_state[session.BATCH_RESULT] = summary
    app.session_state[session.MIN_CONFIDENCE] = 0.55
    app.run()
    assert not app.exception
    assert any("Run evaluation again" in caption.value for caption in app.caption)


def test_dataset_open_in_detect_handoff():
    runtime.cached_evaluate_folder.clear()
    summary = runtime.cached_evaluate_folder("inference", config.DetectorConfig())
    app = _make_app()
    app.session_state[session.BATCH_FOLDER] = session.FOLDER_INFERENCE
    app.session_state[session.BATCH_RESULT] = summary
    app.run()
    next(button for button in app.button if button.label == "Open in Detect").click().run()
    assert not app.exception
    assert app.session_state[session.DETECT_SOURCE] == session.SOURCE_DATASET
    assert app.session_state[session.DATASET_SELECTION] in {row.name for row in summary.rows}


def test_dataset_empty_folder_shows_caption(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "folder_path", lambda key: tmp_path)
    app = _make_app()
    app.run()
    assert not app.exception
    assert any("No images found in this folder." in caption.value for caption in app.caption)
    run_button = next(button for button in app.button if button.label == "Run evaluation")
    assert run_button.disabled is True
