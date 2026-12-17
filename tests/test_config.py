"""Tests for detector configuration, scoring constants, and dataset discovery."""

from dataclasses import fields

import pytest

from snorlax import config


def test_detector_config_defaults():
    cfg = config.DetectorConfig()
    assert cfg.min_confidence == 0.30
    assert cfg.blue_hue_range == (85, 135)
    assert (cfg.blue_sat_min, cfg.blue_val_min) == (50, 60)
    assert (cfg.cream_sat_max, cfg.cream_val_min) == (80, 140)
    assert cfg.min_blob_area_ratio == 0.02
    assert cfg.morph_kernel_size == 5
    assert hash(cfg) == hash(config.DetectorConfig())
    assert cfg != config.DetectorConfig(min_confidence=0.5)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_confidence": -0.1},
        {"min_confidence": 1.1},
        {"blue_hue_range": (150, 100)},
        {"blue_hue_range": (0, 180)},
        {"blue_sat_min": 256},
        {"blue_val_min": -1},
        {"cream_sat_max": 300},
        {"cream_val_min": 256},
        {"min_blob_area_ratio": 1.5},
        {"morph_kernel_size": 0},
    ],
)
def test_detector_config_validation(kwargs):
    with pytest.raises(ValueError):
        config.DetectorConfig(**kwargs)


def test_scoring_constants():
    assert config.SCORING_WEIGHTS == {
        "cream": 0.30,
        "aspect": 0.25,
        "fill": 0.20,
        "circularity": 0.15,
        "border": 0.10,
    }
    assert sum(config.SCORING_WEIGHTS.values()) == pytest.approx(1.0)
    assert (config.FILL_FULL_SCORE, config.CIRCULARITY_FULL_SCORE, config.CREAM_FULL_SCORE) == (
        0.70,
        0.50,
        0.40,
    )
    assert (config.ASPECT_PENALTY_THRESHOLD, config.ASPECT_PENALTY_FACTOR) == (0.35, 0.30)
    assert (config.CREAM_PENALTY_THRESHOLD, config.CREAM_PENALTY_FACTOR) == (0.15, 0.20)
    assert (config.SCATTERED_BLOB_RATIO, config.SCATTERED_PENALTY_FACTOR) == (0.30, 0.80)


def test_parameter_info_covers_all_fields():
    assert tuple(info.key for info in config.PARAMETER_INFO) == tuple(
        f.name for f in fields(config.DetectorConfig)
    )
    defaults = config.DetectorConfig()
    for info in config.PARAMETER_INFO:
        assert info.default == getattr(defaults, info.key)
        assert info.label and info.description


def test_discover_images_natural_sort_and_case_insensitive(tmp_path):
    for name in ["ref_10.jpg", "ref_2.jpg", "ref_1.JPG", "ref_3.png", "notes.txt", "ref_4.webp"]:
        (tmp_path / name).write_bytes(b"x")
    names = [p.name for p in config.discover_images(tmp_path)]
    assert names == ["ref_1.JPG", "ref_2.jpg", "ref_3.png", "ref_4.webp", "ref_10.jpg"]
    assert config.discover_images(tmp_path / "missing") == []


def test_dataset_names_roundtrip_and_traversal_rejected():
    path = config.resolve_dataset_name("reference/ref_1.jpg")
    assert path == config.DATASET_DIRS["reference"] / "ref_1.jpg"
    assert config.relative_name(path) == "reference/ref_1.jpg"
    for bad in ["other/x.jpg", "reference/../x.jpg", "reference\\x.jpg", "reference", ""]:
        with pytest.raises(ValueError):
            config.resolve_dataset_name(bad)
    with pytest.raises(ValueError):
        config.folder_path("other")


def test_folder_path_returns_configured_dir():
    assert config.folder_path("reference") == config.REFERENCE_DIR
    assert config.folder_path("inference") == config.INFERENCE_DIR
