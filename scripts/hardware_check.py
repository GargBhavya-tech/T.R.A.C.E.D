import argparse
import json
import platform
import time
from pathlib import Path

import cv2
import psutil

def check_gpu():
    try:
        import torch
        if torch.cuda.is_available():
            return {"available": True, "device": torch.cuda.get_device_name(0)}
        return {"available": False, "reason": "torch installed, no CUDA device visible"}
    except ImportError:
        return {"available": "unknown", "reason": "torch not installed yet (Phase 7 dependency)"}

def run_capture_loop(source, duration_s: float):

    try:
        source_arg = int(source)
    except ValueError:
        source_arg = source

    cap = cv2.VideoCapture(source_arg)
    if not cap.isOpened():
        raise RuntimeError(
            f"Could not open source={source!r}. If this is a webcam index, "
            "this sandbox/environment has no camera device attached — run "
            "this script on your actual demo laptop. If it's a file path, "
            "confirm the file exists."
        )

    process = psutil.Process()
    process.cpu_percent(interval=None)

    frame_count = 0
    start = time.time()
    cpu_samples = []

    while time.time() - start < duration_s:
        ok, frame = cap.read()
        if not ok:
            break
        frame_count += 1
        if frame_count % 10 == 0:
            cpu_samples.append(process.cpu_percent(interval=None))

    elapsed = time.time() - start
    cap.release()

    avg_fps = frame_count / elapsed if elapsed > 0 else 0.0
    avg_cpu = sum(cpu_samples) / len(cpu_samples) if cpu_samples else None

    return {
        "source": str(source),
        "duration_s": round(elapsed, 2),
        "frame_count": frame_count,
        "avg_fps": round(avg_fps, 2),
        "avg_cpu_percent": round(avg_cpu, 2) if avg_cpu is not None else None,
    }

def main():
    parser = argparse.ArgumentParser(description="Ticket #2: hardware/compute confirmation")
    parser.add_argument("--source", default="0", help="webcam index or video file path")
    parser.add_argument("--duration", type=float, default=60.0, help="seconds to run the capture loop")
    parser.add_argument("--out", default="data/hardware_report.json")
    args = parser.parse_args()

    report = {
        "platform": platform.platform(),
        "processor": platform.processor() or "unknown",
        "cpu_count_logical": psutil.cpu_count(logical=True),
        "cpu_count_physical": psutil.cpu_count(logical=False),
        "total_ram_gb": round(psutil.virtual_memory().total / (1024 ** 3), 2),
        "gpu": check_gpu(),
    }

    try:
        report["capture_loop"] = run_capture_loop(args.source, args.duration)
        report["capture_loop_status"] = "ok"
    except RuntimeError as e:
        report["capture_loop"] = None
        report["capture_loop_status"] = "skipped"
        report["capture_loop_skip_reason"] = str(e)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2))

    print(json.dumps(report, indent=2))
    print(f"\nWritten to {out_path}")
    print(
        "\nBible Section 8 targets to compare against: ~5 FPS sustained/node, "
        "~80-150ms/frame, ~250-350MB RAM/node, 3-4 concurrent nodes on one laptop."
    )

if __name__ == "__main__":
    main()
