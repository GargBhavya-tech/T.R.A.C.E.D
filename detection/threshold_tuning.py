import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Tuple

import cv2

@dataclass
class ClipSummary:
    clip_path: str
    is_tamper: bool
    split: str
    mean_signal: float

def summarize_clip(clip_path: str, signal_fn: Callable, sample_every: int = 5) -> float:

    cap = cv2.VideoCapture(clip_path)
    if not cap.isOpened():
        raise RuntimeError(f"could not open clip: {clip_path}")
    values = []
    i = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i % sample_every == 0:
            values.append(signal_fn(frame))
        i += 1
    cap.release()
    if not values:
        raise ValueError(f"no frames read from {clip_path}")
    return sum(values) / len(values)

def load_manifest_rows(manifest_path: str, tamper_subtypes: set, no_tamper_label: str = "no_tamper") -> List[dict]:

    rows = []
    path = Path(manifest_path)
    if not path.exists():
        raise FileNotFoundError(f"manifest not found: {manifest_path}")
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            if row["subtype"] in tamper_subtypes:
                rows.append({**row, "is_tamper": True})
            elif row["label"] == no_tamper_label:
                rows.append({**row, "is_tamper": False})
    return rows

def summarize_manifest(rows: List[dict], signal_fn: Callable) -> List[ClipSummary]:
    return [
        ClipSummary(
            clip_path=row["clip_path"],
            is_tamper=row["is_tamper"],
            split=row["split"],
            mean_signal=summarize_clip(row["clip_path"], signal_fn),
        )
        for row in rows
    ]

def _score(summaries: List[ClipSummary], threshold: float) -> dict:

    tp = fp = tn = fn = 0
    for s in summaries:
        predicted_tamper = s.mean_signal < threshold
        if s.is_tamper and predicted_tamper:
            tp += 1
        elif s.is_tamper and not predicted_tamper:
            fn += 1
        elif not s.is_tamper and predicted_tamper:
            fp += 1
        else:
            tn += 1
    return {"tp": tp, "fp": fp, "tn": tn, "fn": fn}

def sweep_best_threshold(summaries: List[ClipSummary]) -> Tuple[float, dict]:

    values = sorted(set(s.mean_signal for s in summaries))
    if len(values) < 2:
        raise ValueError("need at least 2 distinct signal values to sweep a threshold")

    candidates = [(values[i] + values[i + 1]) / 2 for i in range(len(values) - 1)]

    best_threshold, best_accuracy, best_metrics = None, -1.0, None
    for t in candidates:
        metrics = _score(summaries, t)
        accuracy = (metrics["tp"] + metrics["tn"]) / len(summaries)
        if accuracy > best_accuracy:
            best_threshold, best_accuracy, best_metrics = t, accuracy, metrics

    return best_threshold, {**best_metrics, "accuracy": best_accuracy}

def evaluate_threshold(summaries: List[ClipSummary], threshold: float) -> dict:
    return _score(summaries, threshold)
