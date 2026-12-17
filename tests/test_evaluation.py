"""Tests for folder evaluation and the Streamlit cache wrapper."""

import cv2
import pytest

from snorlax import config, evaluation, runtime


def test_evaluate_paths_counts_skips_and_stats(tmp_path, blue_blob_with_cream, plain_gray):
    detected_path = tmp_path / "a.png"
    cv2.imwrite(str(detected_path), blue_blob_with_cream)
    plain_path = tmp_path / "b.png"
    cv2.imwrite(str(plain_path), plain_gray)
    bad = tmp_path / "bad.jpg"
    bad.write_bytes(b"nope")
    cfg = config.DetectorConfig()
    summary = evaluation.evaluate_paths([detected_path, plain_path, bad], cfg, folder="reference")
    assert summary.total == 2 and summary.detected_count == 1
    assert [row.name for row in summary.rows] == ["a.png", "b.png"]
    assert summary.skipped == ("bad.jpg",)
    assert summary.mean_confidence == pytest.approx(
        (summary.rows[0].confidence + summary.rows[1].confidence) / 2
    )
    assert summary.min_confidence == min(row.confidence for row in summary.rows)
    assert summary.config == cfg and summary.elapsed_ms >= 0


def test_evaluate_paths_empty_summary():
    summary = evaluation.evaluate_paths([], config.DetectorConfig())
    assert (summary.total, summary.detected_count) == (0, 0)
    assert summary.mean_confidence is None and summary.min_confidence is None


def test_evaluate_folder_uses_dataset_names(monkeypatch, tmp_path, blue_blob_with_cream):
    folder = tmp_path / "reference"
    folder.mkdir()
    cv2.imwrite(str(folder / "ref_2.png"), blue_blob_with_cream)
    cv2.imwrite(str(folder / "ref_10.png"), blue_blob_with_cream)
    monkeypatch.setattr(config, "folder_path", lambda key: folder)
    summary = evaluation.evaluate_folder("reference", config.DetectorConfig())
    assert [row.name for row in summary.rows] == ["reference/ref_2.png", "reference/ref_10.png"]
    assert summary.detected_count == 2


def test_cached_evaluate_folder_caches(monkeypatch):
    runtime.cached_evaluate_folder.clear()
    calls = []

    def fake(folder_key, cfg):
        calls.append((folder_key, cfg))
        return evaluation.evaluate_paths([], cfg, folder=folder_key)

    monkeypatch.setattr(evaluation, "evaluate_folder", fake)
    cfg = config.DetectorConfig()
    first = runtime.cached_evaluate_folder("reference", cfg)
    second = runtime.cached_evaluate_folder("reference", cfg)
    assert first == second and len(calls) == 1
    runtime.cached_evaluate_folder("inference", cfg)
    assert len(calls) == 2
