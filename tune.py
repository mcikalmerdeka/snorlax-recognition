"""Debug tool for tuning Snorlax detection HSV ranges with a live webcam."""

import cv2
import numpy as np

from snorlax.config import DetectorConfig

_DEFAULT_CONFIG = DetectorConfig()
BLUE_DEFAULTS = {
    "h_lower": _DEFAULT_CONFIG.blue_hue_range[0],
    "h_upper": _DEFAULT_CONFIG.blue_hue_range[1],
    "s_min": _DEFAULT_CONFIG.blue_sat_min,
    "v_min": _DEFAULT_CONFIG.blue_val_min,
}


def main() -> None:
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    print("=" * 50)
    print("Snorlax Detection Tuner")
    print("=" * 50)
    print("Trackbars: adjust to find your Snorlax's blue")
    print("Press 'q' to quit, 'r' to reset")
    print("Matching DetectorConfig fields: blue_hue_range, blue_sat_min, blue_val_min")
    print("-" * 50)

    cv2.namedWindow("Controls", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("Controls", 400, 200)
    cv2.createTrackbar("H lower", "Controls", BLUE_DEFAULTS["h_lower"], 179, lambda x: None)
    cv2.createTrackbar("H upper", "Controls", BLUE_DEFAULTS["h_upper"], 179, lambda x: None)
    cv2.createTrackbar("S min", "Controls", BLUE_DEFAULTS["s_min"], 255, lambda x: None)
    cv2.createTrackbar("V min", "Controls", BLUE_DEFAULTS["v_min"], 255, lambda x: None)

    while True:
        ret, frame = cap.read()
        if not ret:
            continue

        h_l = cv2.getTrackbarPos("H lower", "Controls")
        h_u = cv2.getTrackbarPos("H upper", "Controls")
        s_m = cv2.getTrackbarPos("S min", "Controls")
        v_m = cv2.getTrackbarPos("V min", "Controls")

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        lower = np.array([h_l, s_m, v_m])
        upper = np.array([h_u, 255, 255])
        mask = cv2.inRange(hsv, lower, upper)

        blue_pixels = cv2.countNonZero(mask)
        total_pixels = mask.shape[0] * mask.shape[1]
        blue_pct = blue_pixels / total_pixels * 100

        mask_bgr = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
        stats_text = f"Blue: {blue_pct:.1f}% | H:{h_l}-{h_u} S>{s_m} V>{v_m}"
        cv2.putText(
            mask_bgr,
            stats_text,
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 255, 0),
            2,
        )
        display = np.hstack([frame, mask_bgr])
        cv2.imshow("Original (left) | Blue Mask (right) - Press 'q' to quit", display)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            print("\nFinal values:")
            print(f"  blue_hue_range=({h_l}, {h_u})")
            print(f"  blue_sat_min={s_m}")
            print(f"  blue_val_min={v_m}")
            print(f"Blue percentage: {blue_pct:.1f}%")
            break
        if key == ord("r"):
            cv2.setTrackbarPos("H lower", "Controls", BLUE_DEFAULTS["h_lower"])
            cv2.setTrackbarPos("H upper", "Controls", BLUE_DEFAULTS["h_upper"])
            cv2.setTrackbarPos("S min", "Controls", BLUE_DEFAULTS["s_min"])
            cv2.setTrackbarPos("V min", "Controls", BLUE_DEFAULTS["v_min"])

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
