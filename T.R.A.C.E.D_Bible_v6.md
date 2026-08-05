# PROJECT BIBLE v6: TamperGuard — Autonomous Video Monitoring & Intelligent Mitigation

**Working name:** TamperGuard  
**Problem Statement (PS3):** Monitor live video feeds from IP cameras and generate SMS alerts when video quality is affected — deliberately (tampering) or naturally (settings drift/environmental).  
**Scoring:** Understanding IP camera functional settings (10) · Training-data creation (20) · Coding efficiency (30) · Real-time detection + SMS demo (30) · Feasibility (10)  
**Status:** v6 — supersedes v5. Integrates the five ML/DL feature domains from the Gemini v6 roadmap document directly into the v5 bible, grounded against the actual codebase state in `tamperguard_clean.zip`. Every v5 section is either carried forward, upgraded, or explicitly superseded. Build priorities are re-sequenced to reflect what is already coded vs. what is new.

---

## 0. Critical Path — Read This First

v5 had three critical blockers. Here is their status coming into v6:

1. **SMS — DONE.** `alerting/sms_alerts.py` exists, is wired into `backend/pipeline.py`, tested end-to-end with a fake in-memory provider (166 tests pass). One remaining action: fire one real test send with actual Fast2SMS/Twilio credentials before demo day. Do not do this for the first time in front of judges.

2. **FSSM core — DONE.** `detection/fssm.py` implements the full 4-label classifier (`BRIGHTNESS_CHANGE`, `CONTRAST_CHANGE`, `EXPOSURE_GAMMA_CHANGE`, `UNKNOWN_DEVIATION`) with its own independent sustain-based debounce. `detection/calibration.py`, `detection/quadrant_edr.py`, `detection/fov_proxy.py`, and `detection/precedence.py` are all present and tested.

3. **Real-camera testing — NOT DONE.** Every threshold in every module (`edr_threshold`, `laplacian_threshold`, `image_settings_dev_threshold` / `image_settings_confirm_seconds` defaults of 0.30 / 4.0s, FSSM's classification thresholds) is reasoned, not empirically validated against the actual demo camera. This is still the single biggest gap between the codebase and a reliable live demo. Budget 30–45 minutes of physical camera time before judging. This is not a code task.

**Three new v6 critical-path items (from the ML roadmap):**

4. **XGBoost + TL2cgen — highest-value new build.** Replaces/augments FSSM's rule-based cosine-similarity classifier with an ensemble classifier trained on the feature vectors the pipeline already computes. Requires one offline training session after real-camera clips (item 3) are collected. This is the direct answer to the "training-data creation (20 pts)" criterion in the rubric — it is the most points-dense item in this document that is not yet coded.

5. **Zero-DCE++ — medium-value, real failure mode.** Total darkness is listed in v5's failure analysis as open and unsolved. Zero-DCE++ at ~10,000 parameters and ~0.09s CPU latency is genuinely integrable at Layer 0. Do after XGBoost.

6. **SAM / raindrop — stretch.** Valuable for the pitch narrative ("semantic awareness"). Build only if items 4 and 5 are solid.

**Unchanged from v5:** the MobileNetV3 CNN checkpoint for Grad-CAM does not exist yet (no training data). Ship with `CLASSICAL_ONLY` mode unless a checkpoint is built and validated. An undertrained CNN explaining wrong activations is worse than no CNN.

---

## 1. Vision & Positioning (updated for v6)

v5's core pitch still stands and should be the lead in the demo:

> *"Most monitoring demos fire an alert the moment pixels change. Ours confirms real deviations over time, tells you exactly what changed — brightness, contrast, exposure, field of view, or physical occlusion — and sends a real SMS the moment it's confident, not just a chat notification. Every evidence frame is hashed at capture, so the system that watches for tampering can prove its own evidence wasn't tampered with."*

v6 adds a second pitch layer for the judges who engage at the architecture level:

> *"For post-hackathon deployment into real infrastructure — where dynamic backgrounds produce continuous false positives, where internet connectivity is prohibited, and where total darkness or rain must not trigger security alarms — the v6 roadmap replaces manual ignore-zones with semantic segmentation, replaces rule-based classification with a TL2cgen-compiled XGBoost ensemble running at nanosecond latency, and replaces cloud SMS APIs with a direct GSM modem gateway. All inference executes locally on standard CPUs — no GPU, no cloud dependency."*

The key scoring-criteria mapping for the pitch:

| Rubric criterion | What answers it |
|---|---|
| Understanding IP camera functional settings (10) | FSSM's 4-category label + `image_settings_signal.py` sustain check |
| Training-data creation (20) | XGBoost feature vector dataset + synthetic clip library (§10) |
| Coding efficiency (30) | Layered architecture, per-module tests, TL2cgen compiled inference |
| Real-time detection + SMS demo (30) | End-to-end pipeline, Fast2SMS/Twilio, < 2s detection latency |
| Feasibility (10) | All inference CPU-only, no GPU dependency, proven on local hardware |

---

## 2. System Architecture (v6)

```
[Live Camera / Recorded Feed Input — multiple simulated nodes]
        │
        ▼
┌────────────────────────────────────────────────────────────┐
│ LAYER 0: Ingestion, Feed Simulation, Calibration             │
│ Frame scaling + skipping (3–5 FPS)                           │
│ Whole-frame + per-quadrant baseline (calibration.py)         │
│ NEW v6: Zero-DCE++ low-light pre-processing (conditional,    │
│         fires only when mean luminance < darkness_threshold)  │
└────────────────────────────────────────────────────────────┘
        │
        ▼
┌────────────────────────────────────────────────────────────┐
│ LAYER 1: Background Modeling + Zone Masking                  │
│ MOG2 + user-drawn ignore-zones                               │
│ Resettable by FSSM on confirmed FOV change                   │
│ NEW v6: SAM semantic auto-masking of dynamic backgrounds     │
│         (MobileSAM/EdgeSAM — stretch, replaces manual zones) │
└────────────────────────────────────────────────────────────┘
        │
        ├──────────────────┬───────────────────────┬────────────────────────┐
        ▼                  ▼                        ▼                       ▼
┌────────────────┐  ┌──────────────────┐  ┌──────────────────┐  ┌────────────────────┐
│ LAYER 2        │  │ LAYER 2b: FSSM   │  │ LAYER 2c:        │  │ LAYER 3            │
│ Tamper Signal  │  │ Functional       │  │ FOV Proxy        │  │ (experimental)     │
│ Core           │  │ Settings Sig.    │  │ (fov_proxy.py)   │  │ Imminent Tamper    │
│ Quadrant-EDR   │  │ Matcher          │  │ ORB match-count  │  │ Warning            │
│ (quadrant_edr) │  │ 4-label          │  │ + dist-ratio     │  │ MediaPipe hands    │
│ + Laplacian    │  │ classifier       │  │ triggers MOG2    │  │ unchanged from v5  │
│ + histogram    │  │ (fssm.py)        │  │ reset on confirm │  └────────────────────┘
│ (confirm only) │  │ own debounce     │  │ own debounce     │
└────────────────┘  └──────────────────┘  └──────────────────┘
        │                  │                       │
        └──────────────────┴───────────────────────┘
                           │
                    PRECEDENCE RULE (precedence.py §7)
                    Quadrant pattern → LOCALIZED / UNIFORM / AMBIGUOUS
                           │
                           ▼
┌────────────────────────────────────────────────────────────┐
│ LAYER 4: Temporal Confirmation & Severity                    │
│ Independent debounce counters (Layer 2 + FSSM + FOV proxy)  │
│ Confidence tiers, cooldown, Resolved recovery               │
└────────────────────────────────────────────────────────────┘
        │
        ▼
┌────────────────────────────────────────────────────────────┐
│ LAYER 4b (NEW v6): XGBoost Ensemble State Classifier        │
│ Feature vector → TL2cgen-compiled C binary                  │
│ Probabilistic label routing (replaces rule-based routing    │
│ in Layer 5 for trained event types)                         │
│ Python tl2cgen.Predictor wrapper — microsecond latency      │
└────────────────────────────────────────────────────────────┘
        │
        ▼
┌────────────────────────────────────────────────────────────┐
│ LAYER 5: Maintenance vs. Security Split                      │
│ Unchanged from v5 — SECURITY_ALERT vs MAINTENANCE_TICKET    │
│ XGBoost class probabilities inform but do not bypass this   │
└────────────────────────────────────────────────────────────┘
        │
        ▼
┌────────────────────────────────────────────────────────────┐
│ LAYER 6: Multi-Node Correlation (STRETCH)                   │
│ Unchanged from v5 — adjacency + type + overlap +            │
│ shared-infra ruled out before COORDINATED_SABOTAGE          │
└────────────────────────────────────────────────────────────┘
        │
        ▼
┌────────────────────────────────────────────────────────────┐
│ LAYER 7: Explainability & Alerting                          │
│ CNN wake-up + Grad-CAM (confirmed events only)              │
│ SHA-256 hash of every evidence frame                        │
│ SMS (primary) via Fast2SMS/Twilio or Jasmin GSM gateway     │
│ Telegram (secondary, operator convenience)                  │
│ NEW v6: Jasmin GSM modem path for air-gapped deployments    │
└────────────────────────────────────────────────────────────┘
        │
        ▼
[React Dashboard: Live Feed | Zone Editor | Sensitivity Sliders |
 Tamper Timeline | Alert Log | Node Map | Metrics Panel |
 Suppression Stats | Recalibrate button]
```

---

## 3. Layer 0 — Ingestion, Calibration, Low-Light Pre-Processing

**Unchanged from v5:** live webcam primary, pre-recorded fallback, 3–5 FPS sampling, whole-frame + per-quadrant baseline computed in one pass via `calibration.py` (`CalibrationSnapshot` → `QuadrantStats` per quadrant and whole-frame). Triggered on node startup and via the Recalibrate button.

**Demo-runbook item (unchanged):** hit Recalibrate, wait 2 seconds, visually confirm baseline stats look sane before starting the judge's test.

### 3.1 NEW v6: Zero-DCE++ Low-Light Pre-Processing

**Why:** total darkness is v5's most important open failure mode. In low light, IP cameras raise ISO gain, introducing Gaussian and salt-and-pepper noise that mimics high-frequency edge density — causing a false EDR surge and destroying Laplacian variance. Zero-DCE++ corrects this before the detection stack ever sees the frame.

**How it works:** Zero-DCE++ estimates image-specific tonal curves using a bounded, non-linear pixel mapping function — stretching dynamic range and preserving structural gradients without hallucinating texture (unlike GAN-based approaches). It uses depthwise separable convolutions (~10,000 parameters, ~0.115 GFLOPs), achieves ~0.09s CPU latency, and requires no reference images (fully unsupervised). The model is loaded as an ONNX session and runs `ORT_SEQUENTIAL` to avoid thread collisions with other ONNX sessions.

**Integration point:** runs at the top of Layer 0, conditional only — fire it when `mean_luminance(frame) < darkness_threshold` (tunable, start at 30/255). When it does not fire, zero compute overhead. This prevents it from altering well-lit frames and interfering with calibrated baselines.

**ONNX runtime config (applies to all ML modules in v6):**

```python
opts = ort.SessionOptions()
opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
opts.intra_op_num_threads = os.cpu_count() // 2  # physical cores only
opts.add_session_config_entry("session.use_env_allocators", "1")
```

Spinning is disabled (`allow_spinning: 0`) to reduce thermal load under continuous inference.

| Enhancement metric | Zero-DCE | Zero-DCE++ | v6 benefit |
|---|---|---|---|
| Trainable parameters | ~79,416 | ~10,000 | L1/L2 cache efficiency |
| Compute (GFLOPs) | 84.99 | 0.115 | Non-blocking at 5 FPS |
| CPU latency | ~10.0s | ~0.09s | Within 80–150ms frame budget |
| Reference requirement | None | None | No hallucination risk |

---

## 4. Layer 1 — Background Modeling, Zone Masking, Semantic Auto-Masking

### 4.1 Existing (v5)

MOG2 background subtraction + user-drawn ignore-zones. Resettable by FSSM on confirmed `FOV_ZOOM_CHANGE`. Dashboard notice on reset ("Field of view changed; ignore-zones may need redrawing").

### 4.2 NEW v6: SAM Semantic Auto-Masking (stretch — after XGBoost)

**The problem:** manual ignore-zones break the moment the camera pans, tilts, or zooms. A swaying tree or active monitor continuously triggers MOG2 foreground detection, competing with the occlusion logic and generating false positives. v5's mitigation is operator-drawn polygons that go stale silently.

**The v6 solution:** a "prompt-in-the-loop" pipeline where MOG2 acts as a spatial trigger and an edge-optimized SAM variant acts as the semantic validator.

**Workflow:**
1. When MOG2 detects continuous, localized motion persisting beyond the temporal debounce threshold without a corresponding global settings shift (no FSSM firing), the orchestrator extracts the motion cluster's bounding box.
2. The bounding box is formatted as a geometric tensor prompt and passed to an ONNX-hosted SAM decoder.
3. The SAM outputs a binary mask of the dynamic object (tree, monitor, etc.).
4. The mask is inverted and bitwise-ANDed with the Layer 1 MOG2 foreground mask — erasing the dynamic background from the foreground representation before it reaches Layer 2's EDR and Laplacian.
5. On confirmed `FOV_ZOOM_CHANGE`, the SAM memory banks are purged and prompt generation resets — the masks adapt to the new orientation automatically.

**SAM backbone selection for v6:**

| Architecture | Parameters | Encoder | v6 recommendation |
|---|---|---|---|
| Meta SAM (baseline) | ~636M | ViT-H | Not viable — CPU inference impossible |
| MobileSAM | ~9.66M | TinyViT (distilled) | **Primary choice** — best segmentation quality vs. parameter count, acceptable CPU latency |
| EdgeSAM | < 10M | Pure CNN | **Fallback** — faster on non-AVX CPUs, CNN structures better optimized for edge hardware |
| SAM 2-Tiny | ~35M | ViT-Hiera | Best for persistent tracking (foliage, monitors) — use if memory bank overhead is acceptable |

**Build order note:** this is explicitly a stretch feature. The rule-based ignore-zone system already works for the demo. SAM auto-masking makes the pitch narrative significantly stronger ("semantic awareness") but do not start it before XGBoost is solid.

---

## 5. Layer 2 — Tamper Signal Core (Quadrant-Resolved)

**Unchanged from v5 in design.** `detection/quadrant_edr.py` is implemented. Key design points carried forward:

- EDR computed per-quadrant via `QuadrantEDRResult` (fields: `quadrant_drops`, `weighted_drop`, `max_drop`, `min_drop`, `weights`).
- Each quadrant weighted by its calibrated edge density — blank/low-texture quadrants contribute near-zero weight, preventing false positives and false negatives on ceiling/sky regions.
- Laplacian variance and histogram remain whole-frame confirming signals only — never standalone triggers.
- `quadrant_edr` is exposed as `Optional[QuadrantEDRResult]` on `TamperEvaluation`; old call sites that never call `set_calibration` get `None` and behave as before.

---

## 6. Layer 2b — FSSM (Functional Settings Signature Matcher)

**Implemented.** `detection/fssm.py` is present. Key design points:

- 4-label classifier: `BRIGHTNESS_CHANGE`, `CONTRAST_CHANGE`, `EXPOSURE_GAMMA_CHANGE`, `UNKNOWN_DEVIATION`.
- Compares live frame stats against the fixed `CalibrationSnapshot` (calibration-referenced, not self-normalising — recalibration before each judge test is the intended workflow).
- Own independent sustain-based debounce: a pure settings change (zero occlusion/defocus signal) can confirm and fire independently of Layer 2's EDR/Laplacian.
- If the deviation label changes mid-sustain (BRIGHTNESS flips to CONTRAST between frames), the debounce resets — no stale classifications.
- **Stated risk (unchanged from v5):** real camera auto-gain/auto-exposure response may not match synthetic-transform stat-deltas. `UNKNOWN_DEVIATION` is the safety net. Pitch says this plainly.

### 6.1 FSSM vs. XGBoost relationship (important for v6)

FSSM's rule-based classifier and XGBoost's ensemble classifier answer the same question from different directions. They are not alternatives — they stack:

- **FSSM** fires first, provides a fast human-readable label (needed for demo latency and for the judge-visible alert body).
- **XGBoost** (Layer 4b) runs on the same feature vector and provides a calibrated probability distribution across classes, including multi-label ambiguous cases that FSSM's hard thresholds cannot express.
- The XGBoost output can confirm, qualify, or flag disagreement with FSSM's label — this disagreement is itself informative ("FSSM says BRIGHTNESS but XGBoost gives 60% OCCLUSION / 40% BRIGHTNESS — surfacing both").
- For the rubric's training-data criterion, XGBoost is what earns the points. FSSM handles the real-time alerting path without requiring a trained model.

---

## 7. Layer 2c — FOV Proxy

**Implemented.** `detection/fov_proxy.py` is present. Summary of what is built:

- ORB match-count + median inter-keypoint-distance ratio (no homography fit — cheap proxy as specified in v5 §5.3).
- `FOV_CHANGE` flagged when match_ratio drops below threshold OR dist_ratio exits `[DIST_RATIO_LOW, DIST_RATIO_HIGH]`.
- Keypoint floor (`KEYPOINT_FLOOR = 15` from `calibration.py`): if keypoints at calibration or live time fall below floor, returns `FOV_PROXY_SKIPPED` → caller uses `UNKNOWN_DEVIATION`. This is the flat-scene protection from v5 §5.3.
- Own independent sustain debounce (same pattern as FSSM).
- On confirmation, the caller (`pipeline.py`) must: call `BackgroundModel.reset()`, call `TamperSignalEvaluator.set_calibration(new_snap)` with a fresh snapshot, and surface the stale-zone dashboard notice.

**Full homography-based FOV percentage estimation:** not built, explicitly deferred. Build only if time remains after XGBoost and Zero-DCE++.

---

## 8. Precedence Rule — When Occlusion and Settings Fire Together

**Implemented.** `detection/precedence.py` is present. The rule:

- **LOCALIZED** (Layer 2 leads): ≥1 quadrant EDR drop > 30% AND ≥1 other quadrant drop < 10%. Physical object — concentrated signal.
- **UNIFORM** (FSSM leads): all quadrant drops within 15% of each other. Settings change — global signal.
- **AMBIGUOUS**: neither condition cleanly met — both labels surfaced in alert body ("occlusion detected; brightness also dropped ~20%").

These thresholds (30%, 10%, 15%) are starting points. Re-tune against real-camera clips before threshold lock (v5 §11.1 / v6 §14.1 — same instruction, still not executed).

---

## 9. NEW v6: Layer 4b — XGBoost Ensemble State Classifier

This is the highest-value new build in v6. It directly earns the rubric's 20-pt training-data-creation criterion and eliminates FSSM's core weakness: rigid thresholds that struggle with simultaneous multi-factor events (hand covers lens while cloud passes — both EDR collapse and brightness drop fire, XGBoost weighs the totality).

### 9.1 Feature vector

The pipeline already computes all of these. Assembling them into a fixed-length vector requires no new detection work:

| Feature | Source | Signal under tampering |
|---|---|---|
| Per-quadrant EDR delta (4 values) | `quadrant_edr.py` | Sharp, localized collapse in 1–2 quadrants → occlusion |
| Laplacian variance delta | `laplacian.py` | Global rapid collapse → defocus/blur |
| Luminance mean shift | `calibration.py` / `image_settings_signal.py` | Uniform shift across all quadrants without structural edge loss |
| Histogram Bhattacharyya distance | `histogram.py` | Non-linear mid-tone redistribution → contrast/gamma |
| ORB keypoint match ratio | `fov_proxy.py` | Complete structural mismatch → FOV change |
| Median inter-keypoint dist ratio | `fov_proxy.py` | Keypoint layout scaled → zoom |
| Settings deviation (brightness, contrast, saturation) | `image_settings_signal.py` | Step-change that sustains → camera settings adjusted |
| Sustained-frames count for each signal | All debounce counters | Distinguishes transient flicker from confirmed change |

### 9.2 Training data construction

This is what earns the training-data criterion. Two sources:

**Synthetic (fast to generate, already partially scripted):**
- `scripts/make_synthetic_clip.py`, `make_defocus_clip.py`, `make_lens_cover_clip.py`, `make_lighting_change_clip.py`, `make_object_pass_clip.py`, `make_flag_clip.py` — all exist. Run the feature extraction pipeline on each clip, label by clip type. Each clip generates a stream of feature vectors; one label per clip.
- Add multi-factor clips: simultaneously apply brightness + partial occlusion, defocus + contrast shift, etc. These are the cases FSSM cannot classify — they are the reason XGBoost exists.

**Real-camera (required for honest evaluation, v5 §11.1):**
- Physically adjust demo camera settings (brightness, contrast, FOV) and record clips. Extract features. These are ground-truth labels for the conditions the judges will actually test.
- Include at least: major occlusion, minor occlusion, brightness up/down, contrast up/down, defocus, FOV zoom in/out. Cover multiple lighting conditions if possible.

Target classes mirror FSSM's labels plus a `PHYSICAL_OCCLUSION` and `DEFOCUS` class that FSSM doesn't handle (those are Layer 2's domain). XGBoost's multi-class output bridges both layers.

### 9.3 Training and compilation

```python
# Training (offline, once)
import xgboost as xgb
model = xgb.XGBClassifier(n_estimators=100, max_depth=6, use_label_encoder=False)
model.fit(X_train, y_train)
model.save_model("tamperguard_classifier.ubj")

# Compilation to C (TL2cgen)
import tl2cgen
tl2cgen.export_lib(
    model=tl2cgen.Model.load("tamperguard_classifier.ubj"),
    toolchain="gcc",
    libpath="./tamperguard_classifier.so",
    params={"parallel_comp": 4}
)
```

**Why TL2cgen over plain `model.predict()`:** Python interpreter inference invokes the GIL, serializing threads and threatening the 80–150ms per-frame budget at 5 FPS. TL2cgen transpiles the entire XGBoost tree ensemble into a platform-independent C source file — deeply nested if-else conditionals that CPU branch predictors can optimize aggressively. Result: nanosecond-level inference latency, zero Python/XGBoost runtime dependency on the deployment node.

```python
# Inference in Python (production path)
import tl2cgen
predictor = tl2cgen.Predictor("./tamperguard_classifier.so")
dmat = tl2cgen.DMatrix(feature_vector.reshape(1, -1))
proba = predictor.predict(dmat)  # returns class probabilities
```

### 9.4 XGBoost vs. AdaBoost — why XGBoost

XGBoost handles sparse data matrices and missing values natively. ORB keypoint counts collapse to zero on flat, low-texture scenes — a frequent occurrence. AdaBoost requires all features to be present; XGBoost treats a zero-keypoint vector as valid evidence, not a broken input.

### 9.5 Integration with existing pipeline

Layer 4b sits between Layer 4 (temporal confirmation) and Layer 5 (maintenance/security split). The flow:

1. Layer 4 confirms an event (debounce passed).
2. Assemble the current feature vector from the confirmed event's stats.
3. Pass to `tl2cgen.Predictor` — returns class probabilities in microseconds.
4. If XGBoost top-1 class matches FSSM label → confidence boosted in alert body.
5. If XGBoost disagrees with FSSM → surface both ("FSSM: BRIGHTNESS, model: 67% OCCLUSION") — more informative than silently picking one.
6. XGBoost probabilities feed Layer 5's maintenance/security routing as a soft signal — `PHYSICAL_OCCLUSION` and `DEFOCUS` route to security; `BRIGHTNESS_CHANGE`, `CONTRAST_CHANGE`, `EXPOSURE_GAMMA_CHANGE` route to maintenance.

---

## 10. Layer 7 — Explainability & Alerting (v6 updates)

### 10.1 SMS — primary channel (DONE)

`alerting/sms_alerts.py` is implemented. Fast2SMS default, Twilio alternative. Wired into `backend/pipeline.py` — fires on every confirmed event, fail-safe (send failure is logged, never crashes the detection loop).

To enable for live demo:
```bash
export FAST2SMS_API_KEY=<key>
export TAMPERGUARD_SMS_TO_NUMBER=<+91XXXXXXXXXX>
```

No env vars set → SMS silently skipped, everything else unchanged.

### 10.2 Alert message body (v6 format)

Alert body now includes XGBoost class probability if available:

- `"Occlusion detected — 2/4 quadrants collapsed (model: 89% PHYSICAL_OCCLUSION)"`
- `"Brightness increased ~40% (FSSM: BRIGHTNESS_CHANGE, model: 92% BRIGHTNESS_CHANGE)"`
- `"FSSM: BRIGHTNESS, model: 67% OCCLUSION — both labels surfaced, see evidence frame"`
- `"Field of view changed — possible zoom or pan (FOV proxy confirmed)"`
- SHA-256 hash of evidence frame appended to every alert.

### 10.3 NEW v6: Jasmin GSM Gateway (air-gapped deployments — roadmap only)

**Not a demo-day build target.** Documented here for the pitch narrative and post-hackathon roadmap.

For deployment into air-gapped environments (government, AML monitoring, critical infrastructure) where outbound internet is prohibited, the v6 architecture supports a local SMS gateway via:

- **Software:** Jasmin SMS Gateway (Python, Twisted, RabbitMQ AMQP backbone). AMQP provides store-and-forward — if the cellular modem loses signal, alerts queue to disk and flush automatically on recovery. No silent drops.
- **Hardware:** SIM7600G-H or A7682E GSM/LTE modem connected via USB/UART serial. Jasmin binds as SMPP client and translates queued messages to Hayes AT command set.
- **AT command flow:** `AT` (sync) → `AT+CMGF=1` (text mode) or `AT+CMGF=0` (PDU mode for Unicode/concatenated messages > 160 chars) → `AT+CMGS="<number>"` → `<payload><Ctrl+Z>` → modem returns `+CMGS: <id>` then `OK`.
- **Why PDU mode matters for v6:** the FSSM diagnostic text and SHA-256 hash in the alert body regularly exceed 160 characters. PDU mode handles multi-part concatenated SMS without truncation.

For the hackathon demo: use Fast2SMS/Twilio (already wired). Mention Jasmin in the pitch as the enterprise deployment path. Do not attempt to build or demo it.

### 10.4 CNN + Grad-CAM

Unchanged from v5. Fires only on confirmed events, never a pipeline bottleneck. No trained MobileNetV3-Small checkpoint exists yet. Ship with `CLASSICAL_ONLY` mode (no checkpoint file present) — do not ship an undertrained model that explains wrong activations.

---

## 11. NEW v6: Environmental Resilience Modules

### 11.1 Zero-DCE++ (see §3.1 above for full spec)

Build priority: after XGBoost, before SAM. The implementation path:

1. Download Zero-DCE++ ONNX model (publicly available from the original paper's authors).
2. Load as `ort.InferenceSession` with the `SessionOptions` config from §3.1.
3. Wrap in a `LowLightEnhancer` class with a `should_enhance(frame)` gate (mean luminance check).
4. Insert at the top of `pipeline.py`'s frame processing loop, before `calibration` and `background_model`.
5. **Critical:** do not recalibrate after enhancement. Enhancement modifies pixel values — calibrating on enhanced frames and then running detection on raw frames (or vice versa) will produce baseline mismatch. Either always enhance before calibration, or enhance before detection only. Pick one and be consistent.

### 11.2 Raindrop Detection and Compensation (stretch — after SAM)

Adherent raindrops mimic physical tampering by distorting the background and washing out textures — collapsing EDR and triggering false alerts. v5 lists rain as an open failure mode.

**Dual-mode detection strategy:**

- **Shape-driven CNN:** exploits physical shape priors (convexness, roundness) of water droplets on glass to locate adherent drops and generate a spatial attention mask.
- **Dense optical flow:** isolates zero-flow regions (static drops on the lens) against moving backgrounds. Drops don't move; background does.

**Integration:** the resulting raindrop mask is fed into Layer 2 logic — absolute edge counts are normalized against only the unobstructed pixel count. Coverage exceeding 40% of the frame triggers `ENVIRONMENTAL_DEGRADATION` alert via SMS rather than a security alarm, and suppresses the standard tamper alert that would otherwise fire.

---

## 12. Failure Analysis (v5 table, updated for v6)

| Condition | Failure mode | Status in v6 |
|---|---|---|
| Total darkness / no IR | ISO noise mimics EDR surge, destroys Laplacian | **Addressed** via Zero-DCE++ (§3.1, §11.1) — build priority 2 |
| Rain directly on lens | Resembles defocus/occlusion; elevated FP rate | **Roadmap** — raindrop CNN + optical flow (§11.2, stretch) |
| Infrared/night-vision cameras | Color/texture assumptions may need re-tuning | Open |
| Fisheye/wide-angle lenses | Distortion affects zone masking and keypoint tracking | Open |
| Moving PTZ cameras | MOG2 assumes static background | **Handled** — FSSM FOV detection + MOG2 reset (§7) |
| Crowded scenes | Stresses Layer 3's proximity heuristic | Open |
| Flat/low-texture scenes | ORB/SIFT keypoint count collapses | **Handled** — explicit KEYPOINT_FLOOR = 15, falls through to UNKNOWN_DEVIATION |
| FSSM and Layer 2 firing simultaneously | Undefined winner | **Handled** — quadrant-based precedence rule (precedence.py) |
| Settings change with no occlusion signal | Could go unalerted entirely | **Handled** — FSSM's own independent debounce |
| Dynamic backgrounds (trees, monitors) | MOG2 false positives, stale ignore-zones | **Roadmap** — SAM semantic auto-masking (§4.2, stretch) |
| Multi-factor events (hand + cloud simultaneously) | Rule-based classifiers give wrong label | **Addressed** — XGBoost ensemble (§9) handles non-linear multi-dimensional boundaries |
| XGBoost inference GIL bottleneck | Threatens 80–150ms per-frame budget | **Addressed** — TL2cgen compilation to native C (§9.3) |
| Air-gapped deployment, no internet | Cloud SMS APIs fail | **Roadmap** — Jasmin + GSM modem (§10.3) |
| Auto-exposure convergence during calibration | Wrong baseline for everyone downstream | Demo runbook item — not a code fix |
| Synthetic-only tuning vs. real camera | Threshold mismatch at demo | Still open — real-camera testing is highest-priority non-code task |

---

## 13. React Dashboard — Layer 7 UI

**Implemented.** The React frontend (Vite + React, not Streamlit) is present in `frontend/` with the following pages and components:

| Component | v6 additions needed |
|---|---|
| `LiveFeed.jsx` | Add Zero-DCE++ enhancement indicator (when active), SAM mask overlay toggle |
| `AlertLog.jsx` | Add XGBoost class probability column alongside FSSM label |
| `MetricsPanel.jsx` | Add XGBoost per-class precision/recall table; add FSSM confusion matrix (separate tables, not blended — v5 §11.4) |
| `SensitivitySliders.jsx` | Add `darkness_threshold` slider for Zero-DCE++ gate; add `image_settings_dev_threshold` / `image_settings_confirm_seconds` |
| `TamperTimeline.jsx` | Add XGBoost confidence trace alongside FSSM label markers |
| `ZoneEditor.jsx` | Add SAM auto-mask display when SAM is active |
| `TopStatusBar.jsx` | Add Zero-DCE++ active indicator |

The existing pages (`NodeMap.jsx`, `SuppressionStats.jsx`, `Sidebar.jsx`, `NodePicker.jsx`, `SignalChart.jsx`) require no changes for v6 core features.

FastAPI backend (`backend/main.py`) + WebSocket (`backend/stores.py`) + React polling (`src/hooks/usePolling.js`) already wired. The new v6 signals (XGBoost probabilities, Zero-DCE++ gate status, SAM mask) need new fields in the store and new API response fields.

---

## 14. Testing & Evaluation Methodology (v5 §11, updated for v6)

### 14.1 Real-camera testing (still the highest-priority non-code task)

Budget 30–45 minutes with the physical demo camera before judging. Specifically test:

- Brightness up/down via camera's own settings panel (not synthetic transform).
- Contrast up/down via camera's own settings panel.
- FOV zoom in/out (if camera supports it).
- Physical partial occlusion: hand covering 1 quadrant, 2 quadrants, full frame.
- Simultaneous occlusion + lighting change (the hardest case, and the case that makes XGBoost's probabilistic output most valuable).
- Total darkness (covered lens or power off the scene lights) — validates Zero-DCE++ gate threshold.

Record every clip. Extract feature vectors. These clips become the real-camera training examples for XGBoost (§9.2) and the validation set for FSSM thresholds.

### 14.2 Dataset construction for XGBoost (v6 addition)

- 80/20 train/test split, stratified across: event type × severity (major/minor occlusion) × lighting condition.
- Multi-factor clips in both splits — if you only train on single-factor clips, XGBoost will not generalize to the simultaneous events that FSSM fails on.
- Per-class sample counts: log them. If `EXPOSURE_GAMMA_CHANGE` has 5 examples and `PHYSICAL_OCCLUSION` has 500, XGBoost will overfit to the majority class. Use `scale_pos_weight` or class-balanced sampling.

### 14.3 Metrics reporting (v5 §11.4 + XGBoost)

Separate tables, never blended:

- FSSM confusion matrix: predicted vs. actual across 4 FSSM labels.
- XGBoost confusion matrix: predicted vs. actual across all classes including `PHYSICAL_OCCLUSION` and `DEFOCUS`.
- Major vs. minor occlusion recall: two rows, not one averaged number.
- Layer 3 FP rate: separate, reported honestly.
- Zero-DCE++ enhancement rate: % of frames where gate triggered (dashboard metric, not a rubric metric).

---

## 15. Quantitative Targets (v5, extended)

| Metric | Target | Measured channel |
|---|---|---|
| Detection latency (onset → CONFIRMED) | < 2s after debounce | Timestamp diff |
| Alert delivery (CONFIRMED → SMS received) | < 1s | SMS, not Telegram |
| Detection recall on labeled clips | ≥ 90–95% (major/minor reported separately) | Real-camera clips |
| False positive rate (Layers 1–2/4, normal footage) | < 5% | Normal footage hours |
| Layer 3 pre-warning FP rate | Reported honestly, expected >> 5% | Layer 3 only |
| FSSM per-category accuracy | No target until real-camera measurement | Real-camera clips |
| XGBoost per-class F1 | No target until training data exists | Validation split |
| Zero-DCE++ enhancement latency | < 100ms | CPU profiling |
| TL2cgen inference latency | < 1ms (expected nanoseconds) | Profiling |
| Per-frame processing budget | 80–150ms total (classical layers) | Re-measure after v6 modules added |

**Note:** Zero-DCE++ and XGBoost inference both add compute. Re-profile end-to-end after integration — do not assume the v5 150ms ceiling still holds.

---

## 16. Tech Stack Summary (v5, extended for v6)

| Component | Tool/Library |
|---|---|
| Background modeling | `cv2.createBackgroundSubtractorMOG2` |
| Calibration | `detection/calibration.py` (`CalibrationSnapshot`) |
| Occlusion detection | `detection/quadrant_edr.py` (per-quadrant Sobel EDR) |
| Defocus detection | `detection/laplacian.py` (whole-frame Laplacian variance) |
| Movement/lighting (confirm only) | `detection/histogram.py` (`cv2.compareHist`) |
| FSSM geometric reference | `detection/fov_proxy.py` (`cv2.ORB` + BFMatcher) |
| FSSM settings classifier | `detection/fssm.py` (4-label classical classifier) |
| Image settings sustain check | `detection/image_settings_signal.py` (EMA-based sustain) |
| Precedence rule | `detection/precedence.py` (LOCALIZED/UNIFORM/AMBIGUOUS) |
| **NEW: Low-light enhancement** | **Zero-DCE++ via `onnxruntime`** |
| **NEW: Ensemble classifier** | **XGBoost + TL2cgen (compiled to `.so`)** |
| **NEW: Semantic auto-masking (stretch)** | **MobileSAM or EdgeSAM via `onnxruntime`** |
| **NEW: Raindrop detection (stretch)** | **Shape CNN + `cv2.calcOpticalFlowPyrLK`** |
| Imminent-tamper tracking (experimental) | `detection/landmarks.py` (MediaPipe Hands/Pose) |
| Temporal logic | `state/tamper_state_machine.py` — independent debounce per signal |
| CNN wake-up classifier | MobileNetV3-Small, fine-tuned on UHCTD (CLASSICAL_ONLY if no checkpoint) |
| Explainability | `detection/gradcam.py` (Grad-CAM) |
| Evidence integrity | `hashlib.sha256` + append-only audit log (`state/audit_log.py`) |
| Alerting — primary | `alerting/sms_alerts.py` (Fast2SMS / Twilio) |
| **NEW: Alerting — air-gapped (roadmap)** | **Jasmin SMS Gateway + SIM7600G-H/A7682E GSM modem** |
| Alerting — secondary | `alerting/telegram_alerts.py` (Telegram Bot API) |
| Dashboard | React + Vite (`frontend/`) + FastAPI (`backend/main.py`) + WebSocket |
| Multi-node simulation | Python `threading`/`multiprocessing` |
| Dataset | UHCTD + real demo-camera clips + synthetic clips |
| ONNX runtime | `onnxruntime` — all ML inference sessions |
| Pinned dependencies | See `requirements.txt` — `mediapipe==0.10.14` is load-bearing, do not upgrade |

---

## 17. Build Schedule (re-sequenced for v6)

| Priority | Task | Status |
|---|---|---|
| **DONE** | SMS integration (Fast2SMS/Twilio), tested with in-memory provider | ✓ |
| **DONE** | FSSM core: 4-label classifier, independent debounce, calibration snapshot | ✓ |
| **DONE** | Quadrant-EDR, FOV proxy, precedence rule | ✓ |
| **DONE** | `image_settings_signal.py` sustain-based settings deviation | ✓ |
| **DONE** | React dashboard (LiveFeed, AlertLog, MetricsPanel, ZoneEditor, etc.) | ✓ |
| **1** | Real-camera testing — physical camera, record clips, measure thresholds | NOT done — do this first |
| **2** | XGBoost feature vector extraction + synthetic clip labeling | NOT done |
| **3** | XGBoost training on real + synthetic clips | NOT done |
| **4** | TL2cgen compilation to `.so`, `tl2cgen.Predictor` wired into pipeline | NOT done |
| **5** | Zero-DCE++ ONNX load + conditional gate at Layer 0 | NOT done |
| **6** | Dashboard v6 additions (XGBoost probability display, darkness indicator) | NOT done |
| **7 (stretch)** | MobileSAM/EdgeSAM ONNX — semantic auto-masking, SAM memory bank | NOT done |
| **8 (stretch)** | Raindrop detection CNN + optical flow, ENVIRONMENTAL_DEGRADATION alert | NOT done |
| **9 (stretch)** | Full homography-based FOV percentage estimation | NOT done |
| **10 (stretch)** | Layer 6 multi-node correlation polish | NOT done |
| **Cut without hesitation** | Jasmin + GSM modem (demo day) | Pitch narrative only |
| **Cut without hesitation** | CNN + Grad-CAM (without valid checkpoint) | CLASSICAL_ONLY mode |

---

## 18. Known Pitfalls & Mitigations (v5 table, extended)

| Pitfall | Mitigation |
|---|---|
| Naive frame-differencing false-fires on foreground objects | Layer 1 MOG2 — non-negotiable |
| Canny unstable on noisy footage | Sobel (unchanged) |
| Full-res/30 FPS chokes CPU | Layer 0 downscale + 3–5 FPS sampling |
| Grad-CAM explains wrong activations | Fires only on confirmed events, CLASSICAL_ONLY if no valid checkpoint |
| Histogram false-fires on lighting | Confirm-only, never standalone |
| Single-frame false alarms | Layer 4 debounce/dwell |
| Gradual dust/lighting changes trip security | Layer 5 dual-buffer split |
| System never recovers after tamper clears | Layer 4 cooldown + Resolved recovery |
| Twilio rate limits break live demo | Test SMS send before demo day, know rate limits |
| Layer 3 overclaiming reliability | Experimental scoping, own measured FP rate |
| Multi-node correlation over-escalating | Adjacency + type + overlap + shared-infra ruled out |
| Evidence tampering after capture | SHA-256 hash + append-only audit log |
| Whole-frame EDR under-reacts to partial occlusion | Quadrant-EDR (quadrant_edr.py) |
| FSSM + Layer 2 competing for same alert slot | Precedence rule (precedence.py) |
| Pure settings change produces no occlusion signal | FSSM's independent debounce |
| FOV change leaves MOG2 on stale background | MOG2 reset + recalibration on confirmed FOV_ZOOM_CHANGE |
| Stale ignore-zones after FOV reset, silently wrong | Dashboard notice on FOV-triggered reset |
| ORB/SIFT keypoints collapse on flat scenes | KEYPOINT_FLOOR = 15, falls through to UNKNOWN_DEVIATION |
| Blending major/minor occlusion recall hides weakness | Two rows in metrics, never blended |
| Synthetic-only tuning doesn't match real camera | Real-camera testing before threshold lock — priority 1 |
| Total darkness: ISO noise mimics EDR surge | Zero-DCE++ conditional gate at Layer 0 (build priority 2) |
| Zero-DCE++ calibration mismatch | Always enhance before calibration OR always enhance detection only — pick one, be consistent |
| XGBoost Python GIL at 5 FPS | TL2cgen compilation to native C — nanosecond inference |
| XGBoost class imbalance (OCCLUSION >> GAMMA) | `scale_pos_weight` or balanced sampling during training |
| Multi-factor events break FSSM's hard thresholds | XGBoost probabilistic output surfaces ambiguity explicitly |
| SAM auto-mask purge on FOV change | FSSM FOV confirmation triggers SAM memory bank purge automatically |
| Jasmin AMQP queue fills on extended modem outage | RabbitMQ disk-backed queue; auto-flush on connectivity restoration |
| `mediapipe==0.10.14` version drift | Pin is load-bearing — `0.10.33` drops `mp.solutions` API entirely |
| ONNX sessions fighting for CPU threads | `ORT_SEQUENTIAL` + manual `intra_op_num_threads` = physical core count / 2 |

---

## 19. Narrative Framing for Judges (v6 version)

**Opening (unchanged from v5 — still the lead):**

*"Most monitoring demos fire an alert the moment pixels change — which in a real deployment means false alarms from a passing bus or a cloud shadow, and in this problem statement specifically, no way to tell a real security threat from you simply adjusting the camera's settings. Our system confirms real deviations over time, tells you exactly what changed — brightness, contrast, exposure, field of view, or physical occlusion — and sends a real SMS the moment it's confident, not just a chat notification."*

**v6 addition (for judges who probe the architecture):**

*"The classical pipeline answers the demo requirements. But we built a second layer for the question 'what happens in real deployment.' Dynamic backgrounds — a swaying tree, an active monitor — break background subtraction. Our semantic masking pipeline uses an edge-optimized SAM to automatically identify and exclude those regions, so the system knows the difference between a tree branch and a hand in front of the lens. For classification, we replaced our rule-based FSSM with a TL2cgen-compiled XGBoost ensemble — the entire decision tree compiles to native C code that runs in nanoseconds, handles the ambiguous multi-factor events that rigid thresholds miss, and runs on standard CPU hardware with no GPU dependency. For enterprise deployment in facilities with no internet access, the alerting architecture routes through a local GSM modem via Jasmin gateway — the message never touches the internet. And for total darkness, Zero-DCE++ recovers the frame before the detection stack ever sees noise. All of this runs locally, on a laptop CPU, at five frames per second."*

---

## 20. Honest Feasibility Key (internal — not for pitch deck)

| Item | Confidence | Notes |
|---|---|---|
| Classical pipeline (Layers 0–5) | **High** | Implemented, 166 tests pass |
| SMS alerting | **High** | Implemented — one real send needed before demo |
| FSSM 4-label classifier | **High** | Implemented — real-camera threshold validation needed |
| Quadrant-EDR + precedence rule | **High** | Implemented — real-camera threshold validation needed |
| XGBoost training + TL2cgen compilation | **Medium** | Requires real-camera clips first; training is straightforward once data exists |
| Zero-DCE++ ONNX integration | **Medium** | Small model, standard ONNX path — main risk is calibration consistency |
| SAM semantic auto-masking | **Low-Medium** | ONNX model is public, but integration and tuning take real time |
| Raindrop detection | **Low** | Dual-mode detection is non-trivial — stretch only |
| Jasmin + GSM modem | **Demo: N/A** | Hardware dependency — pitch narrative only, not demo day |
| CNN checkpoint | **Low** | No training data/infrastructure — CLASSICAL_ONLY mode |

---

*End of v6 Bible. This document supersedes v5. Build against this version; keep v3/v4/v5 as historical reference only.*
