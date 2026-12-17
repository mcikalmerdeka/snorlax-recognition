"""Shared presentation helpers for the Snorlax Recognition app."""

from __future__ import annotations

from typing import Any

import numpy as np
import streamlit as st

from . import imaging
from .config import (
    ASPECT_PENALTY_FACTOR,
    ASPECT_PENALTY_THRESHOLD,
    ASPECT_RAMP_START,
    CIRCULARITY_FULL_SCORE,
    CREAM_CENTER_FRACTION,
    CREAM_FULL_SCORE,
    CREAM_PENALTY_FACTOR,
    CREAM_PENALTY_THRESHOLD,
    FILL_FULL_SCORE,
    SCATTERED_BLOB_RATIO,
    SCATTERED_PENALTY_FACTOR,
    SCORING_WEIGHTS,
    DetectorConfig,
)
from .detector import WEIGHT_ORDER, ScoreBreakdown

_COMPONENT_LABELS = {
    "cream": "Cream center",
    "aspect": "Aspect ratio",
    "fill": "Fill ratio",
    "circularity": "Circularity",
    "border": "Blue border",
}
_METRIC_KEYS = {
    "cream": "cream_ratio",
    "aspect": "aspect_ratio",
    "fill": "fill_ratio",
    "circularity": "circularity",
    "border": "border_score",
}
_DETAIL_LABELS = {
    "cream": "cream ratio",
    "aspect": "aspect ratio",
    "fill": "fill ratio",
    "circularity": "circularity",
    "border": "blue border",
}


def format_confidence(value: float) -> str:
    return f"{value:.1%}"


def format_elapsed_ms(ms: float) -> str:
    if ms < 1000:
        return f"{ms:.0f} ms"
    return f"{ms / 1000:.2f} s"


def format_delta(margin: float) -> str:
    return f"{margin * 100:+.1f} pts"


def score_rows(breakdown: ScoreBreakdown) -> list[dict[str, Any]]:
    """Build the score-breakdown table rows for one breakdown."""
    rows: list[dict[str, Any]] = []
    for key in WEIGHT_ORDER:
        weight = breakdown.weights.get(key, SCORING_WEIGHTS[key])
        score = breakdown.components.get(key, 0.0)
        raw = breakdown.metrics.get(_METRIC_KEYS[key], 0.0)
        rows.append(
            {
                "Component": _COMPONENT_LABELS[key],
                "Weight": weight,
                "Score": score,
                "Weighted": weight * score,
                "Detail": f"{_DETAIL_LABELS[key]} {raw:.2f}",
            }
        )
    return rows


def scoring_table_rows() -> list[dict[str, Any]]:
    """Workflow-page rows describing the scoring model."""
    full_score = {
        "cream": f"cream ratio ≥ {CREAM_FULL_SCORE:.2f} (central {int(CREAM_CENTER_FRACTION * 100)}%)",
        "aspect": f"roundness 1.0 (ramps from {ASPECT_RAMP_START:.2f})",
        "fill": f"fill ratio ≥ {FILL_FULL_SCORE:.2f}",
        "circularity": f"circularity ≥ {CIRCULARITY_FULL_SCORE:.2f}",
        "border": "blue border ratio",
    }
    checks = {
        "cream": "Cream belly inside the blob center",
        "aspect": "Round or squarish blob, not elongated",
        "fill": "Solid filled shape",
        "circularity": "Round contour",
        "border": "Blue surrounds the cream center",
    }
    return [
        {
            "Component": _COMPONENT_LABELS[key],
            "Weight": SCORING_WEIGHTS[key],
            "Full score at": full_score[key],
            "What it checks": checks[key],
        }
        for key in WEIGHT_ORDER
    ]


def penalty_lines() -> list[str]:
    """Workflow-page lines describing the hard-constraint penalties."""
    scattered = (
        f"Scattered blue (blob/blue ratio < {SCATTERED_BLOB_RATIO:.2f}) "
        f"→ score ×{SCATTERED_PENALTY_FACTOR:.1f}"
    )
    return [
        f"Aspect ratio < {ASPECT_PENALTY_THRESHOLD:.2f} → score ×{ASPECT_PENALTY_FACTOR:.1f}",
        f"Cream ratio < {CREAM_PENALTY_THRESHOLD:.2f} → score ×{CREAM_PENALTY_FACTOR:.1f}",
        scattered,
    ]


def status_badge(detected: bool) -> None:
    if detected:
        st.badge("Detected", icon=":material/check_circle:", color="green")
    else:
        st.badge("Not detected", icon=":material/cancel:", color="red")


def render_header_badges(config: DetectorConfig, counts: dict[str, int]) -> None:
    with st.container(horizontal=True):
        st.badge(
            f"Threshold {config.min_confidence:.2f}",
            icon=":material/target:",
            color="blue",
        )
        reference = counts.get("reference", 0)
        inference = counts.get("inference", 0)
        st.badge(
            f"{reference} reference · {inference} inference",
            icon=":material/photo_library:",
            color="gray",
        )
        if config == DetectorConfig():
            st.badge("Default HSV", icon=":material/tune:", color="green")
        else:
            st.badge("Custom HSV", icon=":material/tune:", color="orange")


def render_score_breakdown(breakdown: ScoreBreakdown | None) -> None:
    if breakdown is None:
        st.caption("No qualifying blue blob found.")
        return
    st.dataframe(
        score_rows(breakdown),
        hide_index=True,
        width="stretch",
        column_config={
            "Weight": st.column_config.NumberColumn("Weight", format="%.2f"),
            "Score": st.column_config.ProgressColumn(
                "Score", min_value=0.0, max_value=1.0, format="percent"
            ),
            "Weighted": st.column_config.NumberColumn("Weighted", format="%.3f"),
        },
    )
    if breakdown.penalties:
        st.caption("Penalties applied: " + ", ".join(breakdown.penalties))
    else:
        st.caption("No penalties applied.")


def render_masks(blue_mask: np.ndarray, cream_mask: np.ndarray) -> None:
    columns = st.columns(2)
    columns[0].image(imaging.mask_to_rgb(blue_mask), caption="Blue mask", width="stretch")
    columns[1].image(imaging.mask_to_rgb(cream_mask), caption="Cream mask", width="stretch")
