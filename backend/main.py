from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel

from backend.pipeline import PipelineManager, save_zone_set, load_zone_set, REPO_ROOT
from detection.zone_mask import Zone, ZoneSet

app = FastAPI(title="TamperGuard API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
        "http://localhost:3002",
        "http://127.0.0.1:3002",
        "*"
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

manager = PipelineManager()

def _ensure_demo_clips():

    import subprocess
    import sys

    lobby = REPO_ROOT / "data" / "raw" / "own_clips" / "lobby.mp4"
    parking = REPO_ROOT / "data" / "raw" / "own_clips" / "parking.mp4"
    lobby.parent.mkdir(parents=True, exist_ok=True)

    if not lobby.exists():
        subprocess.run(
            [sys.executable, "scripts/make_state_machine_test_clip.py", "--out", str(lobby)],
            cwd=REPO_ROOT, check=True,
        )
    if not parking.exists():
        subprocess.run(
            [sys.executable, "scripts/make_lens_cover_clip.py", "--out", str(parking),
             "--normal-seconds", "20", "--covered-seconds", "0"],
            cwd=REPO_ROOT, check=True,
        )

@app.on_event("startup")
def _startup():
    _ensure_demo_clips()
    manager.start()

@app.on_event("shutdown")
def _shutdown():
    manager.stop()

@app.get("/api/nodes")
def get_nodes():
    statuses = manager.stores.node_status.get_all()
    out = []
    for node in manager.nodes_config:
        node_id = node["node_id"]
        status = statuses.get(node_id, {"state": "STARTING", "online": False, "error": None})
        out.append({
            "node_id": node_id,
            "source_type": node["source_type"],
            "simulated_physical_zone": node.get("simulated_physical_zone"),
            "adjacent_zone": node.get("adjacent_zone"),
            **status,
        })
    return out

@app.get("/api/health")
def get_health():
    dead = [nid for nid, p in manager.pipelines.items() if not p.is_alive()]
    if dead:
        raise HTTPException(503, {"status": "degraded", "dead_pipelines": dead})
    return {"status": "ok", "pipelines": list(manager.pipelines.keys())}

@app.get("/api/live/{node_id}/frame.jpg")
def get_latest_frame(node_id: str, overlay: bool = False):
    jpeg = manager.stores.frames.get(node_id, overlay=overlay)
    if jpeg is None:
        raise HTTPException(404, f"no frame yet for {node_id}")
    return Response(content=jpeg, media_type="image/jpeg")

@app.websocket("/ws/live/{node_id}")
async def ws_live_feed(websocket: WebSocket, node_id: str):
    await websocket.accept()
    overlay = websocket.query_params.get("overlay") == "1"
    last_sent: Optional[bytes] = None
    try:
        while True:
            jpeg = manager.stores.frames.get(node_id, overlay=overlay)
            if jpeg is not None and jpeg != last_sent:
                await websocket.send_bytes(jpeg)
                last_sent = jpeg
            await asyncio.sleep(0.1)
    except (WebSocketDisconnect, RuntimeError):
        pass

class ZonePayload(BaseModel):
    zone_id: str
    points: list[list[float]]
    label: str = ""

class ZoneSetPayload(BaseModel):
    zones: list[ZonePayload]

@app.get("/api/zones/{node_id}")
def get_zones(node_id: str):
    return load_zone_set(node_id).to_dict()

@app.put("/api/zones/{node_id}")
def put_zones(node_id: str, payload: ZoneSetPayload):
    zone_set = ZoneSet(node_id=node_id)
    for z in payload.zones:
        zone_set.add_zone(Zone(zone_id=z.zone_id, points=[tuple(p) for p in z.points], label=z.label))
    save_zone_set(zone_set)
    manager.reload_zones(node_id)
    return zone_set.to_dict()

class SensitivityPayload(BaseModel):

    edr_threshold: Optional[float] = None
    laplacian_threshold: Optional[float] = None
    histogram_confirm_threshold: Optional[float] = None

    fssm_dev_threshold: Optional[float] = None
    fssm_cv_stable_threshold: Optional[float] = None
    fssm_hist_shape_threshold: Optional[float] = None
    fssm_confirm_seconds: Optional[float] = None

    precedence_localized_drop: Optional[float] = None
    precedence_intact_threshold: Optional[float] = None
    precedence_uniform_margin: Optional[float] = None

    fov_match_ratio_threshold: Optional[float] = None
    fov_dist_ratio_low: Optional[float] = None
    fov_dist_ratio_high: Optional[float] = None
    fov_confirm_seconds: Optional[float] = None

    darkness_threshold: Optional[float] = None

@app.get("/api/sensitivity")
def get_sensitivity():
    return manager.config.snapshot()

@app.put("/api/sensitivity")
def put_sensitivity(payload: SensitivityPayload):
    c = manager.config
    if payload.edr_threshold is not None:
        c.set_edr_threshold(payload.edr_threshold)
    if payload.laplacian_threshold is not None:
        c.set_laplacian_threshold(payload.laplacian_threshold)
    if payload.histogram_confirm_threshold is not None:
        c.set_histogram_confirm_threshold(payload.histogram_confirm_threshold)
    if payload.fssm_dev_threshold is not None:
        c.set_fssm_dev_threshold(payload.fssm_dev_threshold)
    if payload.fssm_cv_stable_threshold is not None:
        c.set_fssm_cv_stable_threshold(payload.fssm_cv_stable_threshold)
    if payload.fssm_hist_shape_threshold is not None:
        c.set_fssm_hist_shape_threshold(payload.fssm_hist_shape_threshold)
    if payload.fssm_confirm_seconds is not None:
        c.set_fssm_confirm_seconds(payload.fssm_confirm_seconds)
    if payload.precedence_localized_drop is not None:
        c.set_precedence_localized_drop(payload.precedence_localized_drop)
    if payload.precedence_intact_threshold is not None:
        c.set_precedence_intact_threshold(payload.precedence_intact_threshold)
    if payload.precedence_uniform_margin is not None:
        c.set_precedence_uniform_margin(payload.precedence_uniform_margin)
    if payload.fov_match_ratio_threshold is not None:
        c.set_fov_match_ratio_threshold(payload.fov_match_ratio_threshold)
    if payload.fov_dist_ratio_low is not None:
        c.set_fov_dist_ratio_low(payload.fov_dist_ratio_low)
    if payload.fov_dist_ratio_high is not None:
        c.set_fov_dist_ratio_high(payload.fov_dist_ratio_high)
    if payload.fov_confirm_seconds is not None:
        c.set_fov_confirm_seconds(payload.fov_confirm_seconds)
    if payload.darkness_threshold is not None:
        c.set_darkness_threshold(payload.darkness_threshold)
    return c.snapshot()

@app.get("/api/timeline/{node_id}")
def get_timeline(node_id: str):
    return manager.stores.timelines.get(node_id)

@app.get("/api/timeline")
def get_all_timelines():
    return manager.stores.timelines.get_all()

@app.get("/api/signal-history/{node_id}")
def get_signal_history(node_id: str):

    return manager.stores.signal_history.get(node_id)

@app.get("/api/alerts")
def get_alerts(within_seconds: Optional[float] = None):
    alerts = manager.stores.alerts.recent(within_seconds)
    return sorted(alerts, key=lambda a: a["timestamp"], reverse=True)

@app.get("/api/audit-log")
def get_audit_log():

    return manager.audit_log.read_all()

@app.get("/api/audit-log/verify")
def verify_audit_log():

    return {"valid": manager.audit_log.verify()}

@app.get("/api/evidence/{filename}")
def get_evidence_frame(filename: str):

    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(400, "invalid filename")
    path = REPO_ROOT / "data" / "evidence" / filename
    if not path.exists():
        raise HTTPException(404, "evidence frame not found")
    return Response(content=path.read_bytes(), media_type="image/png")

@app.get("/api/node-map")
def get_node_map():

    node_map = manager.stores.node_map.get()
    statuses = manager.stores.node_status.get_all()
    for node in node_map.get("nodes", []):
        live_status = statuses.get(node["node_id"])
        if live_status is not None and not live_status["online"]:
            node["status"] = "OFFLINE"
    return node_map

@app.get("/api/suppression-stats")
def get_suppression_stats():

    return manager.stores.suppression.get_all()

@app.get("/api/suppression-counters")
def get_suppression_counters():

    return manager.stores.suppression_counters.get_all()

@app.get("/api/metrics")
def get_metrics():
    hardware_report = None
    hw_path = REPO_ROOT / "data" / "hardware_report.json"
    if hw_path.exists():
        hardware_report = json.loads(hw_path.read_text())

    tuning_manifest = REPO_ROOT / "data" / "labels" / "clip_manifest.csv"

    return {
        "sensitivity": manager.config.snapshot(),
        "hardware_report": hardware_report,
        "real_uhctd_tuning_available": tuning_manifest.exists(),
        "node_frame_counts": {
            node_id: stats.get("frames_processed", 0)
            for node_id, stats in manager.stores.suppression.get_all().items()
        },

        "fssm_confusion_matrix": manager.stores.metrics.get_fssm_confusion_matrix(),
        "occlusion_recall": manager.stores.metrics.get_occlusion_recall(),

        "evaluation_metrics": {
            "precision": None, "recall": None, "f1": None,
            "false_positive_rate": None, "avg_detection_latency_s": None,
            "status": "pending #57 (Phase 9 evaluation harness)",
        },
    }

@app.post("/api/metrics/reset")
def reset_metrics():

    manager.stores.metrics.reset()
    return {"status": "ok", "message": "MetricsStore counters reset"}

@app.post("/api/metrics/record-occlusion")
def record_occlusion(detected: bool, coverage_fraction: float):

    manager.stores.metrics.record_occlusion_event(
        detected=detected,
        coverage_fraction=coverage_fraction,
    )
    return manager.stores.metrics.get_occlusion_recall()

@app.post("/api/metrics/record-fssm-ground-truth")
def record_fssm_ground_truth(predicted_label: Optional[str], ground_truth: Optional[str]):

    manager.stores.metrics.record_fssm_prediction(
        predicted_label=predicted_label,
        ground_truth=ground_truth,
    )
    return manager.stores.metrics.get_fssm_confusion_matrix()
