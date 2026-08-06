# T.R.A.C.E.D — Tamper Response, Anomaly Correlation, and Escalation Dashboard

T.R.A.C.E.D is an autonomous, multi-layered video monitoring, tamper-detection, and alerting system. Designed for IP security cameras, it runs entirely locally on CPU resources to identify, classify, and mitigate deliberate tampering (occlusion, defocus, field-of-view modification) and environmental settings drift (exposure changes, brightness, and contrast modifications).

T.R.A.C.E.D replaces simple motion-detection false alarms with a multi-layered analysis pipeline, explainable AI diagnostics (Grad-CAM), cryptographic audit log verification, and immediate alerting via SMS and Telegram.

---

## System Architecture & Detection Layers

T.R.A.C.E.D organizes its frame-processing pipeline into a set of specialized, modular layers:

```mermaid
graph TD
    Frame[Raw Video Frame] --> L0[Layer 0: Low-Light Enhancer <br> Zero-DCE++]
    L0 --> L1[Layer 1: Background Model & Zone Mask <br> MOG2 Subtractor]
    L1 --> L2[Layer 2: Classical Signal Evaluator <br> EDR / Laplacian / Histogram]
    L1 --> L3[Layer 3: Pre-Warning & Proximity <br> MediaPipe Hands]
    L2 --> L4[Layer 4: State Machine & Cooldown]
    L2 --> L5[Layer 5: Maintenance vs. Security Split]
    L3 --> L7[Layer 7: Explainability & Alerting <br> Grad-CAM / SMS / Telegram]
    L4 --> L6[Layer 6: Multi-Node Correlation]
    L5 --> L7
    L6 --> L7
    L7 --> L8[Layer 8: Web Dashboard <br> React + FastAPI]
```

### Layer 0: Low-Light Enhancement (Zero-DCE++)
- Automatically enhances frames under poor lighting or complete darkness.
- Runs a lightweight Zero-DCE++ ONNX model (~10k parameters) with optimized execution parameters to prevent latency spikes on CPU-bound devices.

### Layer 1: Background Modeling & Zone Masking
- Employs an adaptive MOG2 background subtractor to segment moving objects without locking onto static background shifts.
- Integrates polygon-based zone masking, allowing administrators to exclude areas of continuous motion (e.g. fluttering flags) through the interactive UI.

### Layer 2: Classical Signal Evaluator
Calculates three primary computer vision features to identify video stream interference:
1. **Sobel Edge Density Ratio (EDR):** Detects camera occlusion (e.g., lens covers) by measuring changes in high-frequency edge counts.
2. **Laplacian Variance:** Computes defocus or lens blurring by assessing the variance of the Laplacian operator across the image plane.
3. **Histogram Intersection:** Detects lighting and gamma changes by comparing current color distribution to a moving-average baseline.

### Layer 3: Pre-Warning & Proximity Alerts
- Detects physical approaches to the camera lens using MediaPipe landmark models.
- Tracks hand presence, movement speed, and directional velocity toward the camera center, enabling pre-warning alerts before actual tampering occurs.

### Layer 4: State Machine & Cooldown
- Implements sustain-based timers to debounce transient noise (e.g., a bird passing in front of the lens).
- Assigns severity tiers (`WARNING` vs. `CRITICAL`) based on signal deviation depth.
- Automatically handles the cooldown and resolution sequence back to a `NORMAL` state.

### Layer 5: Maintenance vs. Security Split
- Analyzes rolling signal windows to categorize events.
- **Sudden Step-Changes** (e.g., immediate blackout) route to `SECURITY_ALERT` channels.
- **Gradual Drifts** (e.g., lens dirt buildup, gradual light decay) route to `MAINTENANCE_TICKET` queues.

### Layer 6: Multi-Node Adjacency & Correlation
- Correlates events across physical camera nodes using configured spatial adjacency.
- **Correlated Anomalies:** Simultaneous failures on adjacent nodes with shared infrastructure (e.g. power grid) indicate structural faults.
- **Coordinated Sabotage:** Simultaneous localized tamper alerts on adjacent nodes suggest active perimeter breach attempts.

### Layer 7: Explainability & Alerting
- Highlights model focus regions using Grad-CAM heatmaps for any deep learning-driven classification decisions.
- Dispatches formatted alerts, evidence frames, and status logs to mobile terminals via Telegram and SMS (Fast2SMS/Twilio).

### Layer 8: Web Dashboard
- **Backend:** FastAPI server serving REST APIs and streaming real-time video overlays over WebSockets.
- **Frontend:** React dashboard built with responsive grid systems, SVG node status maps, interactive canvas-drawn zone editors, and real-time timeline charts.

---

## Directory Structure

```
T.R.A.C.E.D/
├── alerting/                # Alert providers and messaging logic
│   ├── sms_alerts.py        # Fast2SMS and Twilio client handlers
│   └── telegram_alerts.py   # Telegram bot messaging and evidence uploaders
├── backend/                 # FastAPI REST API and WebSocket handlers
│   ├── main.py              # Application router, CORS configuration, and events
│   └── pipeline.py          # Node pipeline manager, frame stores, and DB interfaces
├── capture/                 # Camera frame ingestion
│   ├── node_capture.py      # Downscaling, rate-limiting, and OpenCV frame grabbers
│   └── orchestrator.py      # Thread-managed multi-node camera capture pool
├── data/                    # App configurations and evidence files (git-ignored)
│   ├── node_config.json     # Configuration defining nodes, sources, and adjacency
│   └── audit.csv            # Append-only hash-chained audit logs
├── detection/               # Computer vision algorithms and ML inference hooks
│   ├── adjacency.py         # Network spatial configuration loader
│   ├── background_model.py  # MOG2 background subtractor wrappers
│   ├── calibration.py       # Camera baseline configuration script
│   ├── cnn_inference_hook.py# ML classification wrappers for deep learning models
│   ├── edr.py               # Sobel Edge Density Ratio calculations
│   ├── fssm.py              # Functional Settings Signature Matcher (FSSM)
│   ├── gradcam.py           # Grad-CAM heatmap overlay generation
│   ├── landmarks.py         # MediaPipe hand tracking interface
│   ├── laplacian.py         # Blur detection and Laplacian variance
│   └── low_light_enhancer.py# Zero-DCE++ ONNX inference engine
├── frontend/                # React Dashboard Application
│   ├── src/                 # React source code (components, pages, styles)
│   ├── index.html           # Main template configuration
│   └── vite.config.js       # Vite bundler server and port configuration
├── models/                  # Pinned neural network weights
│   └── zero_dce_plus.onnx   # Zero-DCE++ model for low-light execution
├── scripts/                 # Maintenance, dataset prep, and offline training
│   ├── hardware_check.py    # Performance profiling and profiling tools
│   ├── train_xgboost.py     # Offline training script for FSSM classifiers
│   └── tune_edr_threshold.py# Optimal threshold calculators for signal evaluators
├── state/                   # State machines, buffers, and audit loggers
│   ├── audit_log.py         # Append-only SHA-256 chain log manager
│   ├── drift_router.py      # Maintenance vs. security classifier
│   └── tamper_state_machine.py # State machine for transition and cooldowns
└── tests/                   # Complete Unit and Integration Test Suite
```

---

## Setup & Running Guide

### Prerequisites
- Python 3.12+
- Node.js 18+

---

### 1. Backend Server Setup

Clone and initialize the virtual environment:

```powershell
# Navigate to root directory
cd c:\Master_Brain\Projects\tamperguard

# Create and activate virtual environment
python -m venv venv
.\venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

Start the FastAPI application:

```powershell
uvicorn backend.main:app --reload --port 8000
```

The API will be available at `http://localhost:8000` with Swagger docs at `http://localhost:8000/docs`.

---

### 2. Frontend Application Setup

Navigate to the frontend directory, install npm packages, and start the development server:

```powershell
# Navigate to frontend directory
cd frontend

# Install node  dependencies
npm install

# Start Vite dev server
npm run dev
```

The React dashboard will run locally on `http://localhost:3000`.

---

## Security & Verification

T.R.A.C.E.D ensures forensic accountability for every alert generated. 

Every state change is logged to the append-only database [data/audit.csv](file:///c:/Master_Brain/Projects/tamperguard/data/audit.csv). Every log entry contains the cryptographic hash of the current row concatenated with the previous row's hash.

```
Row N Hash = SHA-256(Timestamp + NodeID + State + ImageHash + Row N-1 Hash)
```

The dashboard runs a verification check using `AuditLog.verify()`. If any history log, timestamp, or evidence file is altered, deleted, or inserted out of order, the chain verification fails, flag-marking the dashboard log as compromised.
