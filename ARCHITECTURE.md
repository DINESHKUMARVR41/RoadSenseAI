# Architecture

## Components
- React 18 + Vite frontend (`frontend/`).
- FastAPI local API (`backend/app/main.py`).
- SQLite persistence with additive startup migrations (`backend/app/db.py`).
- OpenCV video decode, optional Ultralytics YOLO11n detector and lightweight IoU tracker (`backend/app/vision.py`).
- Frame-sampled candidate event generation and temporal episode grouping (`backend/app/analysis.py`).
- In-process camera worker (`backend/app/live.py`).
- ReportLab PDF output.

## Data flow
Recorded video -> upload and metadata -> analysis job -> sampled-frame detector -> IoU tracks -> same-frame pixel proximity candidates -> temporal event episodes -> site/zone aggregation -> officer alert screening -> human review -> advisory intervention and report.

## Persistent intelligence
Episodes are assigned a normalized 10×10 image-plane zone and grouped by site. A temporal episode collapses repeated observations of the same track pair and zone within a 5-second gap. Alert evaluation counts episodes and distinct analysis IDs per site-zone. Distinct analysis IDs are only a proxy for independent sessions; the current data model does not robustly verify physical camera identity, camera alignment or separate monitoring-session boundaries.

## Limitations
- IoU tracking is lightweight and may switch IDs during occlusion or dense traffic.
- Image-plane zone grids are camera-relative and require stable framing.
- Live monitoring remains in-process and is not durable.
- No authentication, role management, encryption at rest, job queue or hardened RTSP credential handling.
- No validated camera calibration workflow or exposure normalization.
- Recommendations and costs are illustrative decision support only.
