from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
import pickle
import warnings

from capture.node_capture import NodeCapture
from detection.adjacency import AdjacencyConfig
from detection.background_model import BackgroundModel
from detection.cnn_inference_hook import CNNInferenceHook, ConfirmedEvent
from detection.escalation import escalate
from detection.evidence_capture import EvidenceCapture
from detection.node_correlation import match_events
from detection.node_map_data import build_node_map
from detection.sensitivity_config import SensitivityConfig
from detection.shared_infra_check import HeartbeatMonitor
from detection.zone_mask import ZoneSet
from detection.zoned_background_model import ZonedBackgroundModel
from detection.tamper_signal_evaluator import TamperSignalEvaluator
from detection.low_light_enhancer import LowLightEnhancer
from state.audit_log import AuditLog
from state.cnn_fusion import FusionOutcome, resolve as resolve_fusion
from state.security_alert import SecurityAlert, infer_tamper_type_from_evaluation
from state.tamper_state_machine import TamperStateMachine, State

from backend.stores import Stores

REPO_ROOT = Path(__file__).resolve().parent.parent
ZONES_DIR = REPO_ROOT / "data" / "zones"
EVIDENCE_DIR = REPO_ROOT / "data" / "evidence"
AUDIT_LOG_PATH = REPO_ROOT / "data" / "audit_log.csv"
CNN_MODEL_PATH = REPO_ROOT / "models" / "tamperguard_mobilenetv3.keras"
_LABEL_MAP_PATH = REPO_ROOT / "models" / "tamperguard_label_map.pkl"

# Load IDX_TO_LABEL from the trained label map; fall back to empty dict
# if no model files exist (classical-only mode).
try:
    with open(str(_LABEL_MAP_PATH), "rb") as _f:
        IDX_TO_LABEL: dict = pickle.load(_f)
except Exception:
    IDX_TO_LABEL = {}

def _zone_path(node_id: str) -> Path:
    return ZONES_DIR / f"{node_id}.json"

def load_zone_set(node_id: str) -> ZoneSet:
    path = _zone_path(node_id)
    if path.exists():
        return ZoneSet.load(str(path))
    return ZoneSet(node_id=node_id)

def save_zone_set(zone_set: ZoneSet) -> None:
    ZONES_DIR.mkdir(parents=True, exist_ok=True)
    zone_set.save(str(_zone_path(zone_set.node_id)))

_CONFIRMED_STATES = {State.WARNING.value, State.CRITICAL.value}

def _format_xgb_note(
    xgb_probabilities: Optional[dict],
    fssm_label: Optional[str],
    min_prob: float = 0.40,
) -> str:

    if not xgb_probabilities:
        return ""
    best = max(xgb_probabilities, key=lambda k: xgb_probabilities[k])
    top_p = xgb_probabilities[best]
    if top_p < min_prob:
        return "(model inconclusive)"
    pct = int(round(top_p * 100))
    if fssm_label and best == fssm_label:
        return f"(model: {pct}% {best})"
    if fssm_label:
        return f"(FSSM: {fssm_label}, model: {pct}% {best})"
    return f"(model: {pct}% {best})"

def _composite_overlay(image: np.ndarray, foreground_mask: np.ndarray, ignore_mask: np.ndarray) -> np.ndarray:

    overlay = image.copy()
    overlay[ignore_mask == 255] = (0, 165, 232)
    overlay[foreground_mask == 255] = (60, 220, 60)
    return cv2.addWeighted(overlay, 0.35, image, 0.65, 0)

class NodePipeline(threading.Thread):

    def __init__(self, node_id: str, source_type: str, source, config: SensitivityConfig,
                 stores: Stores, audit_log: AuditLog, on_confirmed_event=None,
                 cnn_hook: Optional[CNNInferenceHook] = None,
                 sms_provider=None, sms_to_number: Optional[str] = None):
        super().__init__(daemon=True, name=f"pipeline-{node_id}")
        self.node_id = node_id
        self.source_type = source_type
        self.source = source
        self.config = config
        self.stores = stores
        self.audit_log = audit_log
        self.on_confirmed_event = on_confirmed_event

        self.sms_provider = sms_provider
        self.sms_to_number = sms_to_number
        self.cnn_hook = cnn_hook
        self._stop_event = threading.Event()
        self._start_time = time.monotonic()
        self._last_sms_sent_time = 0.0

        self.zone_set = load_zone_set(node_id)
        self._reload_zones = threading.Event()
        self._seen_transitions: set = set()
        self._seen_transitions_order: list = []

        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        self.evidence = EvidenceCapture(output_dir=str(EVIDENCE_DIR))

    def request_zone_reload(self):

        self._reload_zones.set()

    def stop(self):
        self._stop_event.set()

    def _build_zoned_bg(self) -> ZonedBackgroundModel:
        self.zone_set = load_zone_set(self.node_id)
        return ZonedBackgroundModel(BackgroundModel(self.node_id), self.zone_set)

    def _open_capture(self) -> Optional[NodeCapture]:
        try:
            return NodeCapture(self.node_id, self.source)
        except RuntimeError as e:
            self.stores.node_status.set(self.node_id, state="OFFLINE", online=False, error=str(e))
            return None

    def run(self):
        retry_delay = 5.0
        max_delay = 60.0

        cap = None
        while not self._stop_event.is_set():
            cap = self._open_capture()
            if cap is not None:
                retry_delay = 5.0
                break
            if self.source_type != "rtsp":
                return
            import time as _time
            _time.sleep(retry_delay)
            retry_delay = min(retry_delay * 2, max_delay)

        if cap is None:
            return

        zoned_bg = self._build_zoned_bg()
        evaluator = TamperSignalEvaluator(self.node_id, self.config)
        machine = TamperStateMachine(self.node_id)

        enhancer = LowLightEnhancer.load()

        while not self._stop_event.is_set():
            if self._reload_zones.is_set():
                zoned_bg = self._build_zoned_bg()
                self._reload_zones.clear()

            frame = cap.read()
            if frame is None:
                if self.source_type == "file":
                    cap.release()
                    cap = self._open_capture()
                    if cap is None:
                        return
                    continue
                else:
                    self.stores.node_status.set(self.node_id, state="OFFLINE", online=False, error="webcam read failed")
                    cap.release()
                    import time as _time
                    _time.sleep(retry_delay)
                    retry_delay = min(retry_delay * 2, max_delay)
                    cap = self._open_capture()
                    if cap is None:
                        continue
                    retry_delay = 5.0
                    continue

            self.evidence.observe(frame.image)

            working_image = frame.image
            frame_enhanced = False
            if enhancer is not None:
                working_image, frame_enhanced = enhancer.enhance(
                    frame.image,
                    darkness_threshold=self.config.darkness_threshold,
                )

            fg_result = zoned_bg.apply(working_image)
            total_pixels = fg_result.mask.size
            ignored_ratio = fg_result.ignored_pixel_count / total_pixels if total_pixels else 0.0
            self.stores.suppression.record(self.node_id, ignored_ratio, fg_result.foreground_ratio)

            evaluation = evaluator.evaluate(working_image)
            evaluation.frame_enhanced = frame_enhanced
            now = time.monotonic() - self._start_time
            prev_state = machine.state
            new_state = machine.update(evaluation, now=now)

            self._flush_new_transitions(machine)
            self._record_signal_point(evaluation, now)
            self._record_suppression_counters(evaluation)

            if (
                evaluation.fov_result is not None
                and evaluation.fov_result.triggered
            ):
                zoned_bg = self._build_zoned_bg()

            last_evidence_capture_at = None
            if prev_state != new_state and new_state.value in _CONFIRMED_STATES and evaluation.triggered:
                last_evidence_capture_at = self._record_confirmed_event(
                    evaluation, frame.image, wall_time=time.time(), machine=machine)

            if new_state == State.RESOLVED:
                self.audit_log.append(self.node_id, "RESOLVED")

            self.stores.node_status.set(
                self.node_id, state=new_state.value, online=True,
                last_evidence_capture_at=last_evidence_capture_at,
            )

            ok, jpeg = cv2.imencode(".jpg", frame.image, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
            overlay_jpeg_bytes = None
            ignore_mask = self.zone_set.to_mask(frame.image.shape)
            ok_overlay, overlay_jpeg = cv2.imencode(
                ".jpg", _composite_overlay(frame.image, fg_result.mask, ignore_mask),
                [int(cv2.IMWRITE_JPEG_QUALITY), 70],
            )
            if ok_overlay:
                overlay_jpeg_bytes = overlay_jpeg.tobytes()
            if ok:
                self.stores.frames.set(self.node_id, jpeg.tobytes(), overlay_jpeg_bytes)

        cap.release()

    def _flush_new_transitions(self, machine: TamperStateMachine):

        for t in machine.history:
            key = (t.frame_index, t.timestamp, t.to_state.value)
            if key not in self._seen_transitions:
                self._seen_transitions.add(key)
                self._seen_transitions_order.append(key)
                if len(self._seen_transitions_order) > 10_000:
                    evicted = self._seen_transitions_order.pop(0)
                    self._seen_transitions.discard(evicted)
                self.stores.timelines.append(self.node_id, {
                    "frame_index": t.frame_index, "timestamp": t.timestamp,
                    "from_state": t.from_state.value, "to_state": t.to_state.value,
                    "reason": t.reason,
                })

                if "flicker" in t.reason:
                    self.stores.suppression_counters.record_debounce_suppression(self.node_id)

    def _record_signal_point(self, evaluation, now: float):

        qedr = evaluation.quadrant_edr
        fov = evaluation.fov_result
        prec = evaluation.precedence
        self.stores.signal_history.append(self.node_id, {
            "t": now,

            "edr": evaluation.edr,
            "laplacian_variance": evaluation.laplacian_variance,
            "histogram_intersection": evaluation.histogram_intersection,
            "triggered": evaluation.triggered,
            "confidence": evaluation.confidence,

            "settings_triggered": evaluation.settings_triggered,
            "fssm_label": evaluation.fssm_label,

            "quadrant_drops": qedr.quadrant_drops if qedr is not None else None,
            "weighted_drop": qedr.weighted_drop if qedr is not None else None,

            "precedence_decision": prec.decision if prec is not None else None,
            "precedence_leading_label": prec.leading_label if prec is not None else None,
            "precedence_alert_note": prec.alert_note if prec is not None else None,

            "fov_triggered": fov.triggered if fov is not None else False,
            "fov_skipped": fov.skipped if fov is not None else True,
            "fov_match_ratio": fov.match_ratio if fov is not None else None,
        })

    def _record_suppression_counters(self, evaluation):
        self.stores.suppression_counters.record_frame(self.node_id)

        if (
            not evaluation.triggered
            and evaluation.histogram_intersection is not None
            and evaluation.histogram_intersection < self.config.histogram_confirm_threshold
        ):
            self.stores.suppression_counters.record_histogram_guard_suppression(self.node_id)

    def _record_confirmed_event(self, evaluation, image: np.ndarray, wall_time: float,
                                 machine: TamperStateMachine) -> Optional[float]:
        try:
            tamper_type = infer_tamper_type_from_evaluation(evaluation)
        except ValueError:
            return None

        cnn_result = None
        if self.cnn_hook is not None:
            cnn_result = self.cnn_hook.notify_confirmed_event(
                ConfirmedEvent(node_id=self.node_id, frame=image, timestamp=wall_time)
            )
        fusion = resolve_fusion(cnn_result, IDX_TO_LABEL)

        if fusion.outcome == FusionOutcome.CNN_VETOED:
            self.stores.suppression_counters.record_cnn_veto_suppression(self.node_id)
            machine.reset_reference_to_current(evaluation)
            return None

        evidence_frame = self.evidence.capture(self.node_id, image)
        audit_entry = self.audit_log.append(self.node_id, "ALERT", evidence_hash=evidence_frame.sha256)

        display_label = (
            evaluation.precedence.leading_label
            if evaluation.precedence is not None
            else tamper_type
        )

        alert_note = (
            evaluation.precedence.alert_note
            if evaluation.precedence is not None
            else display_label
        )

        alert = SecurityAlert(node_id=self.node_id, tamper_type=display_label, timestamp=wall_time)

        xgb_note = _format_xgb_note(evaluation.xgb_probabilities, evaluation.fssm_label)
        self.stores.alerts.append({
            "node_id": alert.node_id, "tamper_type": alert.tamper_type,
            "timestamp": alert.timestamp, "correlation_status": None,
            "confidence": evaluation.confidence,
            "evidence_hash": evidence_frame.sha256,
            "evidence_filename": Path(evidence_frame.frame_path).name,
            "chain_hash": audit_entry.chain_hash,
            "fusion_outcome": fusion.outcome.value,
            "cnn_predicted_class": fusion.cnn_predicted_class,
            "cnn_confidence": fusion.cnn_confidence,

            "fssm_label": evaluation.fssm_label,
            "precedence_decision": (
                evaluation.precedence.decision if evaluation.precedence is not None else None
            ),
            "alert_note": alert_note,

            "xgb_probabilities": evaluation.xgb_probabilities,
            "xgb_note": xgb_note,

            "frame_enhanced": evaluation.frame_enhanced,
        })
        if self.on_confirmed_event:
            self.on_confirmed_event(alert)

        self.stores.metrics.record_fssm_prediction(
            predicted_label=evaluation.fssm_label,
            ground_truth=None,
        )

        self._send_sms_alert(alert, tier=machine.tier, evidence_hash=evidence_frame.sha256)

        return wall_time

    def _send_sms_alert(self, alert: SecurityAlert, tier, evidence_hash: str) -> None:

        if self.sms_provider is None or self.sms_to_number is None:
            return

        # RATE LIMITING: Prevent alert spam when fluttering between WARNING and CRITICAL
        now = time.time()
        if now - self._last_sms_sent_time < 60.0:
            print(f"[NodePipeline:{self.node_id}] Suppressing SMS alert (rate limited: < 60s)")
            return
        self._last_sms_sent_time = now

        from alerting.sms_alerts import TamperAlert as SMSAlert, send_sms_alert
        severity = tier.value if tier is not None else "WARNING"
        sms_alert = SMSAlert(
            node_id=alert.node_id, tamper_type=alert.tamper_type,
            severity=severity, evidence_hash=evidence_hash,
        )
        try:
            send_sms_alert(self.sms_provider, self.sms_to_number, sms_alert)
        except Exception as e:
            print(f"[NodePipeline:{self.node_id}] SMS alert send failed: {e}")

class Correlator(threading.Thread):

    def __init__(self, stores: Stores, adjacency: AdjacencyConfig, interval_s: float = 2.0):
        super().__init__(daemon=True, name="correlator")
        self.stores = stores
        self.adjacency = adjacency
        self.interval_s = interval_s
        self.monitor = HeartbeatMonitor()
        for node_id in adjacency.all_node_ids():

            self.monitor.set_status(node_id, power_ok=True, network_ok=True)
        self._stop_event = threading.Event()

    def stop(self):
        self._stop_event.set()

    def run(self):
        while not self._stop_event.is_set():
            time.sleep(self.interval_s)
            recent = self.stores.alerts.recent(within_seconds=30.0)
            alerts = [SecurityAlert(a["node_id"], a["tamper_type"], a["timestamp"]) for a in recent]

            matches = match_events(alerts, self.adjacency, time_window_s=15.0)
            results = [escalate(m, self.monitor) for m in matches]

            for r in results:
                self.stores.alerts.update_correlation(
                    r.matched_pair.alert_a.node_id, r.matched_pair.alert_a.timestamp, r.status.value)
                self.stores.alerts.update_correlation(
                    r.matched_pair.alert_b.node_id, r.matched_pair.alert_b.timestamp, r.status.value)

            node_map = build_node_map(self.adjacency.all_node_ids(), results)
            self.stores.node_map.set(node_map.to_dict())

class PipelineManager:

    def __init__(self, node_config_path: str = str(REPO_ROOT / "data" / "node_config.json")):
        self.config = SensitivityConfig()
        self.stores = Stores()
        self.node_config_path = node_config_path
        with open(node_config_path) as f:
            self.nodes_config = json.load(f)["nodes"]

        self.adjacency = AdjacencyConfig(node_config_path)
        self.audit_log = AuditLog(str(AUDIT_LOG_PATH))
        self.pipelines: dict[str, NodePipeline] = {}
        self.correlator = Correlator(self.stores, self.adjacency)
        self.cnn_hook = self._try_load_cnn_hook()
        self.sms_provider = self._try_load_sms_provider()
        self.sms_to_number = os.environ.get("TAMPERGUARD_SMS_TO_NUMBER")

    @staticmethod
    def _try_load_sms_provider():
        providers = []
        
        from alerting.sms_alerts import Fast2SMSProvider, GreenAPIProvider, CompositeProvider
        
        try:
            if os.environ.get("FAST2SMS_API_KEY"):
                providers.append(Fast2SMSProvider())
        except Exception as e:
            print(f"[PipelineManager] Fast2SMS init failed: {e}")
            
        try:
            if os.environ.get("GREEN_API_INSTANCE_ID") and os.environ.get("GREEN_API_TOKEN"):
                providers.append(GreenAPIProvider())
        except Exception as e:
            print(f"[PipelineManager] Green API init failed: {e}")
            
        if not providers:
            print("[PipelineManager] No valid SMS/WhatsApp credentials found — alerts disabled")
            return None
            
        return CompositeProvider(providers)

    @staticmethod
    def _try_load_cnn_hook() -> Optional[CNNInferenceHook]:

        if not CNN_MODEL_PATH.exists():
            return None
        
        try:
            import tensorflow as tf
            model = tf.keras.models.load_model(str(CNN_MODEL_PATH))
            print(f"[PipelineManager] Loaded Keras CNN from {CNN_MODEL_PATH}")
        except Exception as e:
            print(f"[PipelineManager] could not load CNN model at "
                  f"{CNN_MODEL_PATH}: {e} — running classical-only")
            return None
            
        return CNNInferenceHook(model)

    def start(self):
        for node in self.nodes_config:
            pipeline = NodePipeline(
                node_id=node["node_id"], source_type=node["source_type"], source=node["source"],
                config=self.config, stores=self.stores, audit_log=self.audit_log,
                cnn_hook=self.cnn_hook,
                sms_provider=self.sms_provider, sms_to_number=self.sms_to_number,
            )
            self.pipelines[node["node_id"]] = pipeline
            pipeline.start()
        self.correlator.start()
        self._watchdog = threading.Thread(target=self._watchdog_loop, daemon=True, name="pipeline-watchdog")
        self._watchdog.start()

    def _watchdog_loop(self):
        while True:
            time.sleep(10)
            for node in self.nodes_config:
                node_id = node["node_id"]
                pipeline = self.pipelines.get(node_id)
                if pipeline is not None and not pipeline.is_alive():
                    print(f"[Watchdog] pipeline-{node_id} thread dead — restarting")
                    new_pipeline = NodePipeline(
                        node_id=node["node_id"], source_type=node["source_type"],
                        source=node["source"], config=self.config,
                        stores=self.stores, audit_log=self.audit_log,
                        cnn_hook=self.cnn_hook,
                        sms_provider=self.sms_provider, sms_to_number=self.sms_to_number,
                    )
                    self.pipelines[node_id] = new_pipeline
                    new_pipeline.start()

    def stop(self):
        for p in self.pipelines.values():
            p.stop()
        for p in self.pipelines.values():
            p.join(timeout=6.0)
        self.correlator.stop()

    def reload_zones(self, node_id: str):
        if node_id in self.pipelines:
            self.pipelines[node_id].request_zone_reload()
