"""
Snorlax Recognition - Gradio Web UI

Interactive web interface for detecting Snorlax in images
using HSV color + blob shape analysis.
"""

import cv2
import numpy as np
from pathlib import Path

import gradio as gr
from PIL import Image

from src.detector import SnorlaxDetector

# ---------------------------------------------------------------------------
# Initialize detector
# ---------------------------------------------------------------------------
REFERENCE_DIR = "data/reference"
EXAMPLES = [
    ["data/reference/ref_1.jpg", 0.30],
    ["data/reference/ref_5.jpg", 0.30],
    ["data/reference/ref_10.jpg", 0.30],
    ["data/reference/ref_15.jpg", 0.30],
    ["data/reference/ref_20.jpg", 0.30],
]

print(f"Loading reference images from: {REFERENCE_DIR}")
detector = SnorlaxDetector(reference_dir=REFERENCE_DIR, min_confidence=0.30)


# ---------------------------------------------------------------------------
# Detection logic
# ---------------------------------------------------------------------------
def detect_snorlax(image: np.ndarray, min_confidence: float):
    """
    Run Snorlax detection on an uploaded or webcam-captured image.

    Args:
        image: RGB numpy array from Gradio (or None)
        min_confidence: Detection threshold (0.0 - 1.0)

    Returns:
        Tuple of (annotated_image, status_text, confidence_text, blue_mask_img, cream_mask_img)
    """
    if image is None:
        blank = np.zeros((240, 320, 3), dtype=np.uint8)
        return blank, "No image provided", "N/A", blank, blank

    # Gradio gives us RGB — convert to BGR for OpenCV
    frame = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)

    # Update detector threshold dynamically
    detector.min_confidence = min_confidence

    # Run detection with debug visualisation
    debug = detector.get_debug_info(frame)

    # Convert annotated frame BGR -> RGB for Gradio
    annotated_rgb = cv2.cvtColor(debug["annotated_frame"], cv2.COLOR_BGR2RGB)

    # Convert masks to 3-channel RGB for display
    blue_mask_rgb = cv2.cvtColor(debug["blue_mask"], cv2.COLOR_GRAY2RGB)
    cream_mask_rgb = cv2.cvtColor(debug["cream_mask"], cv2.COLOR_GRAY2RGB)

    # Build status strings
    status = "DETECTED" if debug["detected"] else "NOT DETECTED"
    confidence = f"{debug['confidence']:.1%}"

    return annotated_rgb, status, confidence, blue_mask_rgb, cream_mask_rgb


# ---------------------------------------------------------------------------
# Gradio Interface
# ---------------------------------------------------------------------------
def create_ui() -> gr.Blocks:
    with gr.Blocks(title="Snorlax Recognition", theme=gr.themes.Soft()) as demo:
        # Header
        gr.Markdown(
            """
            # 🧸 Snorlax Recognition
            Detect **Snorlax** plush toys in images using computer vision.

            **How it works:** HSV colour thresholding finds blue regions, blob analysis
            scores each candidate for roundness, fill ratio, and cream belly verification.
            """
        )

        with gr.Row():
            # ---- Inputs --------------------------------------------------
            with gr.Column(scale=1):
                gr.Markdown("### 📸 Input")
                input_image = gr.Image(
                    label="Upload or use webcam",
                    sources=["upload", "webcam"],
                    type="numpy",
                    height=400,
                )

                min_confidence = gr.Slider(
                    minimum=0.0,
                    maximum=1.0,
                    step=0.05,
                    value=0.30,
                    label="Minimum Confidence Threshold",
                    info="Lower = more sensitive; Higher = fewer false positives",
                )

                detect_btn = gr.Button("Detect Snorlax", variant="primary")

                gr.Examples(
                    examples=EXAMPLES,
                    inputs=[input_image, min_confidence],
                    label="Example Images",
                )

            # ---- Outputs -------------------------------------------------
            with gr.Column(scale=1):
                gr.Markdown("### 🎯 Result")
                output_image = gr.Image(
                    label="Annotated Image",
                    type="numpy",
                    height=400,
                )

                with gr.Row():
                    status_text = gr.Textbox(
                        label="Detection Status",
                        interactive=False,
                    )
                    confidence_text = gr.Textbox(
                        label="Confidence Score",
                        interactive=False,
                    )

        # ---- Debug visualisations ----------------------------------------
        with gr.Accordion("Debug Visualisations", open=False):
            gr.Markdown("*Blue mask* shows regions detected as Snorlax body blue. *Cream mask* shows cream/white belly regions.")
            with gr.Row():
                blue_mask_out = gr.Image(label="Blue Mask", type="numpy")
                cream_mask_out = gr.Image(label="Cream Mask", type="numpy")

        # ---- Event wiring ------------------------------------------------
        detect_btn.click(
            fn=detect_snorlax,
            inputs=[input_image, min_confidence],
            outputs=[output_image, status_text, confidence_text, blue_mask_out, cream_mask_out],
        )

        # Auto-run on example click by wiring example selection to detection
        # (Gradio handles this automatically when inputs match)

    return demo


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    demo = create_ui()
    demo.launch()
