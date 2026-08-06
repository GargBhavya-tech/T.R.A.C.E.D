"""
feed.py — bare-minimum IP camera capture. Open feed, preview, record.

Usage:
    python feed.py --source "rtsp://192.168.1.64:554/stream1"
    python feed.py --source 0   # local webcam test
"""
import argparse
import time
from pathlib import Path
from datetime import datetime  # <-- Add this line
import cv2

def open_capture(source):
    try:
        source = int(source)
    except ValueError:
        pass
    backend = cv2.CAP_ANY if isinstance(source, int) else cv2.CAP_FFMPEG
    cap = cv2.VideoCapture(source, backend)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return cap


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--out", default="data/raw/capture.mp4")
    parser.add_argument("--fps", type=float, default=15.0)
    args = parser.parse_args()

    cap = open_capture(args.source)
    if not cap.isOpened():
        print(f"[ERROR] could not open source: {args.source}")
        return

    print(f"[INFO] Connected. Press 'r' to start/stop recording, 'q' to quit.")

    writer = None
    recording = False
    fail_count = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            fail_count += 1
            if fail_count > 30:
                print("[WARN] stream dropped, reconnecting...")
                cap.release()
                time.sleep(2)
                cap = open_capture(args.source)
                fail_count = 0
            continue
        fail_count = 0

        display = frame.copy()
        if recording:
            cv2.putText(display, "REC", (20, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
            writer.write(frame)

        cv2.imshow("Feed", display)
        key = cv2.waitKey(1) & 0xFF

        if key == ord("q"):
            break

        if key == ord("r"):
            if not recording:
                Path(args.out).parent.mkdir(parents=True, exist_ok=True)
                h, w = frame.shape[:2]
                fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                writer = cv2.VideoWriter(args.out, fourcc, args.fps, (w, h))
                recording = True
                print(f"[REC] -> {args.out}")
            else:
                writer.release()
                writer = None
                recording = False
                print(f"[SAVED] {args.out}")

    if writer:
        writer.release()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()