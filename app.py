"""
Snorlax Recognition - Gradio Web UI

Interactive web interface for detecting Snorlax in images
using HSV color + blob shape analysis.

Supports two modes:
1. Image Upload   — single-shot detection on uploaded or snapped images
2. Live Camera    — real-time continuous inference from the webcam stream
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
# Detection logic — upload mode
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
# Detection logic — live stream mode
# ---------------------------------------------------------------------------
def detect_stream(frame: np.ndarray, min_confidence: float):
    """
    Stream-friendly Snorlax detection.

    Called repeatedly by the Gradio .stream() event while the webcam is
    active. Returns a lightweight tuple of (annotated_image, status, confidence)
    to keep latency low.

    Args:
        frame: RGB numpy array streamed from the browser webcam
        min_confidence: Detection threshold (0.0 - 1.0)

    Returns:
        Tuple of (annotated_rgb, status_text, confidence_text)
    """
    if frame is None:
        blank = np.zeros((240, 320, 3), dtype=np.uint8)
        return blank, "No frame", "N/A"

    # Gradio webcam gives RGB — convert to BGR for OpenCV
    frame_bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

    # Update threshold dynamically (slider can change mid-stream)
    detector.min_confidence = min_confidence

    # Run detection with debug info (includes annotated frame)
    debug = detector.get_debug_info(frame_bgr)

    # Convert annotated frame back to RGB for Gradio display
    annotated_rgb = cv2.cvtColor(debug["annotated_frame"], cv2.COLOR_BGR2RGB)

    status = "DETECTED" if debug["detected"] else "NOT DETECTED"
    confidence = f"{debug['confidence']:.1%}"

    return annotated_rgb, status, confidence


# ---------------------------------------------------------------------------
# Gradio Interface
# ---------------------------------------------------------------------------
def create_ui() -> gr.Blocks:
    with gr.Blocks(title="Snorlax Recognition") as demo:
        # Header
        gr.Markdown(
            """
            # 🧸 Snorlax Recognition
            Detect **Snorlax** plush toys in images using computer vision.

            **How it works:** HSV colour thresholding finds blue regions, blob analysis
            scores each candidate for roundness, fill ratio, and cream belly verification.
            """
        )

        with gr.Tabs():
            # =====================================================================
            # TAB 1 — Image Upload
            # =====================================================================
            with gr.TabItem("📸 Image Upload"):
                with gr.Row():
                    # ---- Inputs ----------------------------------------------
                    with gr.Column(scale=1):
                        gr.Markdown("### Upload or Snap")
                        input_image = gr.Image(
                            label="Drop an image or take a photo",
                            sources=["upload", "webcam"],
                            type="numpy",
                            height=400,
                        )

                        upload_confidence = gr.Slider(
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
                            inputs=[input_image, upload_confidence],
                            label="Example Images",
                        )

                    # ---- Outputs ---------------------------------------------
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

                # ---- Debug visualisations --------------------------------
                with gr.Accordion("Debug Visualisations", open=False):
                    gr.Markdown(
                        "*Blue mask* shows regions detected as Snorlax body blue. "
                        "*Cream mask* shows cream/white belly regions."
                    )
                    with gr.Row():
                        blue_mask_out = gr.Image(label="Blue Mask", type="numpy")
                        cream_mask_out = gr.Image(label="Cream Mask", type="numpy")

                # ---- Event wiring ----------------------------------------
                detect_btn.click(
                    fn=detect_snorlax,
                    inputs=[input_image, upload_confidence],
                    outputs=[
                        output_image,
                        status_text,
                        confidence_text,
                        blue_mask_out,
                        cream_mask_out,
                    ],
                )

            # =====================================================================
            # TAB 2 — Live Camera Stream
            # =====================================================================
            with gr.TabItem("📹 Live Camera Stream"):
                gr.Markdown(
                    """
                    **Real-time detection** from your webcam.
                    
                    1. Click the 📷 icon inside the *Camera Feed* panel to start your webcam
                    2. The stream will automatically begin — detection runs on every frame
                    3. Adjust the confidence slider at any time (changes take effect immediately)
                    4. The stream stops automatically after 60 seconds (re-click 📷 to restart)
                    """
                )

                with gr.Row():
                    # ---- Camera input ----------------------------------------
                    with gr.Column(scale=1):
                        gr.Markdown("### Camera Feed")
                        stream_input = gr.Image(
                            label="Click the camera icon to start",
                            sources=["webcam"],
                            type="numpy",
                            height=400,
                        )

                        stream_confidence = gr.Slider(
                            minimum=0.0,
                            maximum=1.0,
                            step=0.05,
                            value=0.30,
                            label="Confidence Threshold",
                            info="Adjust anytime — changes apply to the next frame",
                        )

                    # ---- Stream output ---------------------------------------
                    with gr.Column(scale=1):
                        gr.Markdown("### 🎯 Live Detection")
                        stream_output = gr.Image(
                            label="Annotated Stream",
                            streaming=True,
                            height=400,
                        )

                        with gr.Row():
                            stream_status = gr.Textbox(
                                label="Status",
                                interactive=False,
                            )
                            stream_confidence_text = gr.Textbox(
                                label="Confidence",
                                interactive=False,
                            )

                # ---- Stream event wiring ---------------------------------
                # Gradio's .stream() continuously captures webcam frames and
                # invokes detect_stream() at stream_every intervals.
                # time_limit caps each session so one user doesn't monopolise
                # the queue on Hugging Face Spaces.
                stream_input.stream(
                    fn=detect_stream,
                    inputs=[stream_input, stream_confidence],
                    outputs=[stream_output, stream_status, stream_confidence_text],
                    time_limit=60,
                    stream_every=0.15,
                    concurrency_limit=30,
                )

    return demo


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    demo = create_ui()
    demo.launch(theme=gr.themes.Soft())
