"""Streamlit caching wrappers around pure analysis functions."""

from __future__ import annotations

import streamlit as st

from . import evaluation
from .config import DetectorConfig
from .evaluation import EvaluationSummary


@st.cache_data(ttl="10m", max_entries=16, show_spinner=False)
def cached_evaluate_folder(folder_key: str, config: DetectorConfig) -> EvaluationSummary:
    """Cached folder evaluation keyed by folder key and frozen config."""
    return evaluation.evaluate_folder(folder_key, config)
