<div align="center">

# 🛡️ T.R.A.C.E.D

**The complete system for robust, multi-layered security camera tamper detection.**

[![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)](https://python.org)
[![OpenCV](https://img.shields.io/badge/OpenCV-4.x-green.svg)](https://opencv.org)
[![React](https://img.shields.io/badge/React-18-61dafb.svg)](https://reactjs.org)
[![Build Status](https://img.shields.io/badge/Status-Production_Ready-brightgreen.svg)]()

![Hero Image Placeholder](docs/hero_image.png)

</div>

---

## 📖 Overview

T.R.A.C.E.D solves a critical problem in physical security: **differentiating between malicious tampering and natural environmental changes.** 

A naive system sounds the alarm when a cloud passes, lighting shifts, or dust settles. T.R.A.C.E.D is built to answer four critical questions before ever triggering an alert:
1. **Did the raw signal change?**
2. **Was it physical tampering** (occlusion/defocus) or a global settings shift?
3. **Did the change last?** (Filtering out flickers and noise)
4. **Is it urgent?** (Security attack vs. maintenance drift)

Every layer is heavily isolated, entirely stateless, and 100% testable.

---

## ✨ Features

<details open>
<summary><b>Click to expand</b></summary>
<br>

| Feature | Description |
|---------|-------------|
| **Multi-Layered Pipeline** | 7 distinct verification layers catching occlusion, defocus, settings changes, and FOV shifts. |
| **Adaptive Baselines** | Exponential moving averages (EMA) track natural environmental drift to eliminate false positives. |
| **Statistical Discrimination** | Mathematical analysis of Edge Density (EDR), Laplacian variance, and Coefficient of Variation (CV). |
| **Explainable Evidence** | Grad-CAM overlays combined with SHA-256 hashed audit logs ensure high-trust, tamper-proof alerts. |
| **Hardware Agnostic** | Operates entirely on pixel statistics and MOG2 background modeling—no proprietary APIs needed. |
| **Predictive Heuristics** | Early-warning system utilizing MediaPipe to detect hands approaching the lens before occlusion occurs. |

</details>

---

## 🏗️ System Architecture

T.R.A.C.E.D avoids monolithic logic. Instead, it cascades through a series of specialized layers. 

### High-Level Pipeline

```mermaid
graph TD
    classDef calib fill:#6366f1,color:#fff,stroke:#4338ca
    classDef process fill:#2563eb,color:#fff,stroke:#1d4ed8
    classDef route fill:#059669,color:#fff,stroke:#047857
    classDef alert fill:#dc2626,color:#fff,stroke:#b91c1c
    classDef info fill:#4b5563,color:#fff,stroke:#374151

    In((Camera Frame)) --> L0
    
    subgraph "Core Data & State"
        L0[Layer 0: Calibration]:::calib
        L1[Layer 1: Background Modeling]:::process
    end

    L0 --> L1
    L1 --> L2Group

    subgraph "Layer 2: Detection Modalities"
        L2[L2: Occlusion / Defocus]:::process
        L2B[L2b: Settings Signature]:::process
        L2C[L2c: FOV / Zoom Proxy]:::process
    end
    
    L3[Layer 3: Pre-Warning Heuristic]:::info -.-> |Independent| L1

    L2Group --> L4[Layer 4: Temporal Confirmation]:::process
    L4 --> L5[Layer 5: Drift Routing]:::route
    L5 --> L6[Layer 6: Multi-Node Correlation]:::route
    L6 --> L7[Layer 7: Explainability & Alerts]:::alert
```

### Classification & Routing Logic

```mermaid
flowchart LR
    classDef logic fill:#0ea5e9,color:#fff,stroke:#0369a1
    classDef alert fill:#dc2626,color:#fff,stroke:#b91c1c
    classDef maint fill:#d97706,color:#fff,stroke:#b45309

    Signal[Confirmed Deviation] --> Precedence{Precedence Rule}:::logic
    Precedence -->|Localized Drop| Occ[Occlusion Detected]
    Precedence -->|Uniform Drop| Set[Settings Change]
    
    Occ --> Router{Drift Router}:::logic
    Router -->|Short-term Spike > 5x| Alert[Security Alert]:::alert
    Router -->|Long-term Trend| Ticket[Maintenance Ticket]:::maint
```

---

## 🛠️ Tech Stack

| Module | Technology | Purpose |
|--------|------------|---------|
| **Core Detection** | `Python`, `OpenCV`, `NumPy` | Vectorized mathematical processing, MOG2, ORB Keypoints |
| **Heuristics** | `MediaPipe` | Fast hand-landmark detection for early warning |
| **Explainability** | `PyTorch` (MobileNetV3) | Feature extraction and Grad-CAM heatmap visualization |
| **State & Logic** | `Pydantic` | Strongly-typed, stateless dataclasses passing isolated contexts |
| **Backend & API** | `FastAPI`, `WebSockets` | Async real-time telemetry and threshold configuration |
| **Frontend UI** | `React`, `Vite` | Live dashboard, zone editor, and active alert monitoring |

---

## 📸 Screenshots

> **Live Tamper Dashboard**  
![Dashboard](docs/dashboard.png)

> **Detection Pipeline & Grad-CAM Output**  
![Detection](docs/live_detection.png)

---

## 🧠 Deep Dive: The Layers

To keep the overview readable, the raw math and deep edge-case logic have been organized into the sections below.

<details>
<summary><b>Layer 0 & 1: Calibration & Background Modeling</b></summary>

**Layer 0: Calibration**  
Captures a baseline of "normal". It computes Brightness ($\mu$), Contrast ($\sigma$), Edge Density Ratio (EDR), and ORB keypoints.
- Uses a `KEYPOINT_FLOOR` (15) to prevent floating-point explosions on blank walls.

**Layer 1: Background Modeling**  
Uses OpenCV's `createBackgroundSubtractorMOG2` to learn the environment. 
- Applies vectorized boolean masking to ignore operator-defined zones (e.g., spinning fans).
- Adjusts ratio denominators so ignored pixels don't artificially dilute sensitivity.
</details>

<details>
<summary><b>Layer 2: Core Tamper Signals</b></summary>

**L2: Occlusion & Defocus**
- **Occlusion**: Quadrant-resolved EDR. Isolates localized drops (e.g., a hand over one corner) that whole-frame averages would miss.
- **Defocus**: Laplacian Variance. Detects structural blurring caused by clear liquids or physical lens twisting.

**L2b: Functional Settings Signature Matcher (FSSM)**
- Analyzes the Coefficient of Variation ($CV = \sigma/\mu$).
- CV remains constant when brightness changes (linear scaling) but shifts dramatically during contrast/gamma tampering.

**L2c: FOV / Zoom Proxy**
- Compares real-time ORB keypoints to Layer 0 using Lowe's ratio test.
- Automatically forces recalibration if match ratio falls below `0.40` or inter-keypoint distances shift by `30%`.
</details>

<details>
<summary><b>Layer 4 & 5: Temporal Confirmation & Routing</b></summary>

**L4: State Machine & Temporal Confirmation**
- **Dwell Timer**: Signals must persist continuously. Any single-frame gap resets the timer, eliminating flicker noise.
- **Adaptive EMA**: Tracks natural lighting drift ($a = 0.01$). Frozen during tamper candidate events to prevent the system from "learning" an active attack as normal.

**L5: Drift Routing**
- Compares rate of change between a 3-second buffer and a 180-second buffer.
- Ratio $\ge 5.0$ -> `SECURITY_ALERT` (sudden attack). 
- Ratio $< 5.0$ -> `MAINTENANCE_TICKET` (dust buildup, cobwebs).
</details>

<details>
<summary><b>Layer 7: Explainability & Alerting</b></summary>

- **Audit Integrity**: Every frame is hashed via SHA-256 upon capture.
- **Grad-CAM**: Extracts backpropagated importance weights from the final CNN conv layer to visualize trigger regions. Only runs on *confirmed* classical events to preserve CPU.
- **Failsafe Dispatch**: SMS and Telegram alerts run asynchronously. A third-party API failure will never crash the detection loop.
</details>

---

## 🚀 Installation

Follow these steps to deploy T.R.A.C.E.D locally or in production.

### 1. Prerequisites
- Python 3.9+
- Node.js 18+ 
- A valid video source (USB Webcam or RTSP stream)

### 2. Clone & Setup
```bash
git clone https://github.com/yourusername/T.R.A.C.E.D.git
cd T.R.A.C.E.D

# Create and activate a virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install core dependencies
pip install -r requirements.txt
```

### 3. Run the Backend Pipeline
Start the FastAPI server and the background detection loop.
```bash
python -m backend.main
```

### 4. Run the React Dashboard
Open a new terminal to start the UI.
```bash
cd frontend
npm install
npm run dev
```
Navigate to `http://localhost:5173` to configure zones and view the live feed.

---

## 📂 Project Structure

```text
T.R.A.C.E.D/
├── alerting/          # SMS and Telegram dispatch integration
├── backend/           # FastAPI application and WebSocket streams
├── detection/         # Core computer vision layers (Layers 0-7)
├── frontend/          # React + Vite configuration dashboard
├── state/             # Timers, drift routers, and state machines
├── tests/             # 100% test coverage suite
└── README.md
```

---

## 🧪 Testing

T.R.A.C.E.D is built to be mathematically provable. Every module takes an explicit timestamp argument (synthetic clock), meaning multi-minute dwell timers can be tested in milliseconds without using `time.sleep()`.

```bash
# Run the entire test suite
pytest tests/ -v

# Run targeted layer validation
pytest tests/test_fssm.py -v
pytest tests/test_tamper_state_machine.py -v
```

---

## 📚 Glossary

| Term | Definition |
|------|------------|
| **EDR** | Edge Density Ratio; the fraction of "sharp" versus flat pixels in a frame. |
| **MOG2** | Statistical background-subtraction algorithm that adapts over time. |
| **CV** | Coefficient of Variation ($\sigma/\mu$); constant under pure brightness shifts. |
| **Dwell** | The minimum continuous duration a signal must persist to become an alert. |
| **EMA** | Exponential Moving Average; used to track slow environmental drift safely. |
| **Grad-CAM** | Visualizes which pixels most heavily influenced a neural network's output. |

---

<div align="center">
  <sub>Built for precision, transparency, and trust in physical security.</sub>
</div>