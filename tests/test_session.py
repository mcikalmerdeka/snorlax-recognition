"""Tests for session-state helpers and the thread-safe live settings holder."""

import threading

from snorlax import config, session


def test_default_state_and_init_state(monkeypatch):
    monkeypatch.setattr(config, "discover_images", lambda folder: [config.REFERENCE_DIR / "ref_1.jpg"])
    state = session.default_state()
    assert state[session.MIN_CONFIDENCE] == 0.30
    assert state[session.BLUE_HUE_RANGE] == (85, 135)
    assert state[session.DETECT_SOURCE] == session.SOURCE_UPLOAD
    assert state[session.DATASET_SELECTION] == "reference/ref_1.jpg"
    assert state[session.BATCH_FOLDER] == session.FOLDER_REFERENCE
    target = {session.MIN_CONFIDENCE: 0.55}
    session.init_state(target)
    assert target[session.MIN_CONFIDENCE] == 0.55
    assert target[session.DETECT_SOURCE] == session.SOURCE_UPLOAD


def test_default_state_no_images(monkeypatch):
    monkeypatch.setattr(config, "discover_images", lambda folder: [])
    state = session.default_state()
    assert state[session.DATASET_SELECTION] is None


def test_config_from_state_roundtrip_and_inverted_hue():
    state = session.default_state()
    assert session.config_from_state(state) == config.DetectorConfig()
    state[session.MIN_CONFIDENCE] = 0.6
    state[session.BLUE_HUE_RANGE] = (150, 100)
    cfg = session.config_from_state(state)
    assert cfg.min_confidence == 0.6 and cfg.blue_hue_range == (100, 150)
    assert session.is_default_config(config.DetectorConfig()) is True
    assert session.is_default_config(config.DetectorConfig(min_confidence=0.5)) is False


def test_reset_settings_only_touches_config_keys():
    state = session.default_state()
    state[session.MIN_CONFIDENCE] = 0.6
    state[session.BLUE_HUE_RANGE] = (100, 150)
    state[session.LAST_RESULT] = "keep"
    state[session.DETECT_SOURCE] = session.SOURCE_DATASET
    session.reset_settings(state)
    assert state[session.MIN_CONFIDENCE] == 0.30
    assert state[session.BLUE_HUE_RANGE] == (85, 135)
    assert state[session.LAST_RESULT] == "keep"
    assert state[session.DETECT_SOURCE] == session.SOURCE_DATASET


def test_set_dataset_selection_and_live_settings():
    state = {session.DETECT_SOURCE: session.SOURCE_UPLOAD, session.DATASET_SELECTION: None}
    session.set_dataset_selection("inference/inf_1.jpg", state)
    assert state[session.DATASET_SELECTION] == "inference/inf_1.jpg"
    assert state[session.DETECT_SOURCE] == session.SOURCE_DATASET

    holder = session.LiveSettings(config.DetectorConfig())
    assert holder.snapshot() == config.DetectorConfig()
    updated = config.DetectorConfig(min_confidence=0.5)
    holder.update(updated)
    assert holder.snapshot() == updated

    errors = []

    def worker():
        try:
            for index in range(200):
                holder.update(config.DetectorConfig(min_confidence=(index % 10) / 10))
                holder.snapshot()
        except Exception as exc:  # pragma: no cover - failure path
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
