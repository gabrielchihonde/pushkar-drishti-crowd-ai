# 🛡️ CrowdShield India: Real-Time Crowd & Stampede Prevention

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Command_Dashboard-FF4B4B?logo=streamlit&logoColor=white)
![YOLOv8](https://img.shields.io/badge/Ultralytics-YOLOv8n-00FFFF?logo=yolo&logoColor=black)
![CSRNet](https://img.shields.io/badge/Density_Estimation-CSRNet_(LWCC)-orange)
![SQLite](https://img.shields.io/badge/Persistence-SQLite3-003B57?logo=sqlite&logoColor=white)

**CrowdShield India** is an AI-powered crowd analytics and automated emergency response system designed for high-density Indian public gatherings—built specifically for **Godavari Maha Pushkaralu** (*AI Pushkaralu 2K27 — Crowd Management & Security*).

Instead of relying on a single computer vision model that breaks down at scale, CrowdShield dynamically switches between discrete object detection (**YOLOv8n**) and continuous crowd density estimation (**CSRNet**), feeding live capacity metrics into a 3-tier Indian Emergency Response SOP engine with full incident logging and auditability.

---

## 🎯 Key Features

### 1. Adaptive Hybrid Vision Engine (`YOLOv8n` + `CSRNet`)
- **Micro-Scale Detection (Sparse Crowds):** Uses **YOLOv8n** (with automatic FP16 half-precision on CUDA) for fast, individual bounding-box person detection.
- **Macro-Scale Density Estimation (Dense/Aerial Crowds):** Automatically transitions to **CSRNet (ShanghaiTech Part A weights)** to generate headcount estimates and real-time thermal density heatmaps (`COLORMAP_JET` overlay).
- **Hysteresis Switching & Zero-Count Fallback:** Configurable upper/lower thresholds prevent rapid model flapping. If YOLOv8 returns `0` detections on dense/aerial footage where heads are too small, the engine automatically cross-verifies with CSRNet before reporting.

### 2. Automated 3-Tier Emergency Response SOPs
Real-time headcounts are evaluated against configurable ghat/venue capacities (pre-configured for **Pushkar Ghat No. 1, Kotilingala Ghat No. 2, Saraswati Ghat No. 3, Padmavathi Ghat No. 4, and Rajahmundry Godavari Bund Road**):

| Load Threshold | Status | Automated SOP Action |
| :--- | :--- | :--- |
| **< 60%** | 🟢 **GREEN** — Normal Flow | Routine local patrol standby; all entry/exit gates open. |
| **60% – 79%** | 🟡 **YELLOW** — High Congestion | Alerts Local Police Control Room (**Dial 112**) & Marshals; opens Auxiliary Gates B & C and throttles barricades. |
| **≥ 80%** | 🔴 **RED** — Critical Stampede Risk | Triggers emergency dispatch (**Police, NDRF & Ambulance**); closes Main Entry and diverts crowd to Emergency Corridor East & Holding Zone 2. |

### 3. Command Center Reliability & 2-Tier Incident Logging
- **5-Minute Alert Deduplication:** Uses SHA-256 signature hashing (`venue:severity:message`) to aggregate repeated alerts into a single incident with an occurrence counter, preventing operator alert fatigue.
- **Hot & Cold Log Tiers:** Displays the top 5 active incidents on the live dashboard with one-click deep-linking into a paginated, searchable SQLite archive (`pages/all_logs.py`) with CSV export.
- **SOC-Grade Metrics & Audit Trail:** Tracks **MTTD** (Mean Time to Detect), **MTTR** (Mean Time to Resolve), **Alert Fatigue %** (False Positive / Auto-Resolved ratio), and an immutable timestamped SOP Audit Trail.

### 4. Dual Surveillance Modes
- **Live Webcam & Incident Command:** Real-time camera feed with a rolling 50-second crowd surge chart and session CSV reporting.
- **Crowd Video / YouTube URL Simulator:** Test against uploaded `.mp4/.avi/.mov` files or live YouTube URLs (resolved via `yt-dlp`) with an optional *Force CSRNet* toggle for aerial footage.

---

## 📸 Dashboard Preview

| Sparse Crowd Detection (`YOLOv8n`) | Dense Crowd Thermal Heatmap (`CSRNet`) |
| :---: | :---: |
| ![YOLOv8 Detection](assets/demo_yolo.jpg) | ![CSRNet Density](assets/demo_csrnet.jpg) |

### Command Center Reliability KPIs & Live SOP Audit Trail
![Command Center Metrics](assets/demo_metrics.png)

---

## 🏗️ Project Structure

```text
pushkar-drishti-crowd-ai-/
├── app.py                     # Main Streamlit Command Dashboard (Live + Simulator)
├── pages/
│   └── all_logs.py            # Paginated Post-Incident Log Archive & Resolution UI
├── src/
│   ├── vision_engine.py       # Hybrid YOLOv8n + CSRNet engine with hysteresis
│   ├── incident_engine.py     # 3-Tier SOP engine, SQLite DB, deduplication & KPIs
│   ├── logger.py              # 1-Hz session telemetry logger & CSV export
│   └── video_utils.py         # YouTube / URL stream resolver via yt-dlp
├── assets/                    # Cropped dashboard screenshots
├── models/                    # Auto-populated model weights (yolov8n.pt)
├── logs/                      # Auto-created SQLite DB (crowdai_incidents.db)
└── requirements.txt           # Python dependencies
```

---

## 🚀 Quick Start

### 1. Clone the Repository
```bash
git clone [https://github.com/gabrielchihonde/pushkar-drishti-crowd-ai-.git](https://github.com/gabrielchihonde/pushkar-drishti-crowd-ai-.git)
cd pushkar-drishti-crowd-ai
```

### 2. Install Dependencies
```bash
python -m venv venv
source venv/bin/activate        # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

*(Ensure `requirements.txt` includes: `streamlit`, `opencv-python`, `torch`, `numpy`, `pillow`, `ultralytics`, `lwcc`, `pandas`, `yt-dlp`)*

### 3. Run the Command Dashboard
```bash
streamlit run app.py
```

The app will launch at `http://localhost:8501`. Model weights (`yolov8n.pt` and CSRNet `SHA`) download automatically on first run.

---

## 👤 Author

**Gabriel Chihonde**  
*Cybersecurity & Applied AI Developer*

Built for **AI Pushkaralu 2K27** (Adikavi Nannaya University, Rajamahendravaram)

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-0A66C2?logo=linkedin&logoColor=white)](https://www.linkedin.com/in/gabriel-chihonde-b3b353341)
[![GitHub](https://img.shields.io/badge/GitHub-Profile-181717?logo=github&logoColor=white)](https://github.com/gabrielchihonde)
