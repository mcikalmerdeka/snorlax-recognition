"""Session-state keys, defaults, config mapping, and live settings holder."""

from __future__ import annotations

import threading
from typing import Any, Mapping, MutableMapping

import streamlit as st

from . import config as config_mod
from .config import DetectorConfig

MIN_CONFIDENCE = "min_confidence"
BLUE_HUE_RANGE = "blue_hue_range"
BLUE_SAT_MIN = "blue_sat_min"
BLUE_VAL_MIN = "blue_val_min"
CREAM_SAT_MAX = "cream_sat_max"
CREAM_VAL_MIN = "cream_val_min"
MIN_BLOB_AREA_RATIO = "min_blob_area_ratio"
MORPH_KERNEL_SIZE = "morph_kernel_size"

DETECT_SOURCE = "detect_source"
DATASET_SELECTION = "dataset_selection"
LAST_RESULT = "last_result"
BATCH_FOLDER = "batch_folder"
BATCH_RESULT = "batch_result"
LIVE_SETTINGS = "live_settings"
LIVE_CALLBACK = "live_callback"

# Widget-bound keys are page-local (Streamlit clears them when a page stops
# rendering); the keys above stay as cross-page sources of truth.
DETECT_SOURCE_WIDGET = "detect_source_widget"
DETECT_DATASET_WIDGET = "detect_dataset_widget"
BATCH_FOLDER_WIDGET = "batch_folder_widget"
INSPECT_DATASET_WIDGET = "inspect_dataset_widget"

_CONFIG_KEYS = (
    MIN_CONFIDENCE,
    BLUE_HUE_RANGE,
    BLUE_SAT_MIN,
    BLUE_VAL_MIN,
    CREAM_SAT_MAX,
    CREAM_VAL_MIN,
    MIN_BLOB_AREA_RATIO,
    MORPH_KERNEL_SIZE,
)

SOURCE_UPLOAD = "Upload image"
SOURCE_CAMERA = "Camera snapshot"
SOURCE_DATASET = "Dataset image"
SOURCE_OPTIONS = (SOURCE_UPLOAD, SOURCE_CAMERA, SOURCE_DATASET)

FOLDER_REFERENCE = "Reference"
FOLDER_INFERENCE = "Inference"
FOLDER_OPTIONS = (FOLDER_REFERENCE, FOLDER_INFERENCE)
FOLDER_KEYS = {FOLDER_REFERENCE: "reference", FOLDER_INFERENCE: "inference"}


def _default_selection() -> str | None:
    paths = config_mod.discover_images(config_mod.REFERENCE_DIR)
    return config_mod.relative_name(paths[0]) if paths else None


def default_state() -> dict[str, Any]:
    """Fresh defaults for every session key managed by the app."""
    defaults = config_mod.DetectorConfig()
    return {
        MIN_CONFIDENCE: defaults.min_confidence,
        BLUE_HUE_RANGE: defaults.blue_hue_range,
        BLUE_SAT_MIN: defaults.blue_sat_min,
        BLUE_VAL_MIN: defaults.blue_val_min,
        CREAM_SAT_MAX: defaults.cream_sat_max,
        CREAM_VAL_MIN: defaults.cream_val_min,
        MIN_BLOB_AREA_RATIO: defaults.min_blob_area_ratio,
        MORPH_KERNEL_SIZE: defaults.morph_kernel_size,
        DETECT_SOURCE: SOURCE_UPLOAD,
        DATASET_SELECTION: _default_selection(),
        LAST_RESULT: None,
        BATCH_FOLDER: FOLDER_REFERENCE,
        BATCH_RESULT: None,
    }


def init_state(state: MutableMapping[str, Any]) -> None:
    """Apply defaults without overwriting existing values."""
    for key, value in default_state().items():
        state.setdefault(key, value)


def init_session_state() -> None:
    """Apply defaults to Streamlit's session state."""
    init_state(st.session_state)


def config_from_state(state: Mapping[str, Any]) -> DetectorConfig:
    """Build a validated DetectorConfig from session-state values."""
    low, high = state[BLUE_HUE_RANGE]
    hue_low, hue_high = int(min(low, high)), int(max(low, high))
    return DetectorConfig(
        min_confidence=float(state[MIN_CONFIDENCE]),
        blue_hue_range=(hue_low, hue_high),
        blue_sat_min=int(state[BLUE_SAT_MIN]),
        blue_val_min=int(state[BLUE_VAL_MIN]),
        cream_sat_max=int(state[CREAM_SAT_MAX]),
        cream_val_min=int(state[CREAM_VAL_MIN]),
        min_blob_area_ratio=float(state[MIN_BLOB_AREA_RATIO]),
        morph_kernel_size=int(state[MORPH_KERNEL_SIZE]),
    )


def current_config() -> DetectorConfig:
    """Current detector config from Streamlit session state."""
    return config_from_state(st.session_state)


def is_default_config(config: DetectorConfig) -> bool:
    """True when the config equals the built-in defaults."""
    return config == DetectorConfig()


def reset_settings(state: MutableMapping[str, Any] | None = None) -> None:
    """Restore only the detector settings keys to defaults."""
    target = st.session_state if state is None else state
    defaults = config_mod.DetectorConfig()
    for key in _CONFIG_KEYS:
        target[key] = getattr(defaults, key)


def set_dataset_selection(name: str, state: MutableMapping[str, Any] | None = None) -> None:
    """Select a dataset image and switch the Detect source to the dataset."""
    target = st.session_state if state is None else state
    if target.get(DATASET_SELECTION) != name:
        target[DATASET_SELECTION] = name
    target[DETECT_SOURCE] = SOURCE_DATASET


class LiveSettings:
    """Thread-safe holder shared between Streamlit reruns and WebRTC callbacks."""

    def __init__(self, config: DetectorConfig) -> None:
        self._lock = threading.Lock()
        self._config = config

    def update(self, config: DetectorConfig) -> None:
        with self._lock:
            self._config = config

    def snapshot(self) -> DetectorConfig:
        with self._lock:
            return self._config


def get_live_holder() -> LiveSettings:
    """Return the per-session LiveSettings holder, creating it once."""
    holder = st.session_state.get(LIVE_SETTINGS)
    if holder is None:
        holder = LiveSettings(current_config())
        st.session_state[LIVE_SETTINGS] = holder
    return holder
