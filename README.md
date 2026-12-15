# RoadSense AI — From Near-Misses to Verified Fixes

RoadSense AI is a local research prototype for reviewing intersection video and organizing potential road-user conflict observations into a human review and engineering follow-up workflow. It connects video intake, optional object detection, candidate review, recurring-zone screening, advisory actions, and descriptive before/after comparisons.

> **Interpretation and safety:** A same-frame pixel-proximity observation is a candidate for human review, not a confirmed near-miss. The project does not currently calculate physical distance, speed, TTC/PET, crash probability, or causal crash reduction. Recommendations and costs are illustrative and require qualified engineering and authority review. The repository does not establish real-world detection accuracy or production readiness.

## 1. Theme and problem

### Theme

**From Near-Misses to Verified Fixes** — help road-safety teams move from video observations toward evidence-linked review and follow-up of potential intersection issues.

### Problem and objectives

Road footage can be difficult to turn into a traceable engineering review. RoadSense AI provides a local prototype workflow to:

- Ingest fixed-camera video or connect to an authorized local webcam or RTSP/RTSPS stream.
- Record video metadata and, when an optional detector is available, road-user observations and tracks.
- Flag simple image-space proximity candidates for human review.
- Group repeated observations into candidate episodes and summarize recurring camera-frame zones by site.
- Support officer alert review, advisory engineering actions, budget prioritization, and descriptive comparison of analyses.
- Produce a PDF summary from stored analysis data.

These objectives describe implemented software workflows, not validated road-safety outcomes.

## 2. Solution overview

The app combines a React dashboard, a FastAPI backend, OpenCV video handling, and a local SQLite database. Users can upload a clip, inspect its metadata, request analysis, review available results, and use related decision-support views. A live-camera page can connect to an authorized camera reachable by the backend host.

### Implemented features

- MP4, AVI, MOV, and MKV upload with a 500 MB default size limit and OpenCV metadata extraction.
- Optional CPU-based Ultralytics YOLO11n detection for selected COCO road-user classes, with a lightweight IoU tracker. Detection output is unavailable when the package or weights cannot be loaded; the app does not fabricate detections.
- Sampled-frame candidate generation using a same-frame centroid distance threshold of 90 pixels for relevant road-user pairs.
- Review statuses for candidate events, temporal grouping into episodes, and aggregation into normalized 10×10 image-plane zones by site.
- Configurable officer-alert threshold evaluation and alert lifecycle review.
- Heatmap, advisory recommendation, editable intervention-cost, and budget-prioritization endpoints/views.
- Same-site before/after analysis comparison, PDF report generation, dataset/model status views, and local live-camera session monitoring.

### System architecture

```mermaid
flowchart LR
    U[React dashboard] -->|HTTP / JSON, video upload| A[FastAPI API]
    A --> V[OpenCV video decode]
    V --> Y[Optional YOLO11n detector]
    Y --> T[IoU tracker]
    T --> C[Pixel-proximity candidates]
    C --> E[Episode and zone aggregation]
    A <--> D[(SQLite database)]
    E --> H[Human review and advisory workflows]
    A --> P[ReportLab PDF]
    L[Authorized webcam or RTSP stream] --> A
```

The backend owns uploads, analysis orchestration, persistence, report output, and the in-process live camera worker. The frontend communicates with the API under `/api`. Analysis background tasks and live sessions run in the API process; they are not durable job workers.

### Technology stack

| Area | Technologies |
|---|---|
| Frontend | React 18, Vite 6, Recharts, Lucide |
| Backend/API | Python, FastAPI, Uvicorn, Pydantic |
| Video and analysis | OpenCV, NumPy, optional Ultralytics YOLO11n, IoU tracker |
| Persistence | SQLite with additive startup schema updates |
| Reports | ReportLab PDF |
| Tests | pytest, FastAPI TestClient, httpx |

## 3. How it works

### Recorded-video workflow

1. The browser uploads a supported video to `POST /api/upload`; the backend checks its extension and size, reads video metadata, stores the file, and links it to a site (the default site is created at startup).
2. The user starts analysis with `POST /api/analyze/{video_id}`. The API creates an analysis record and schedules processing as an in-process background task.
3. OpenCV samples frames at `SAMPLE_EVERY_SECONDS`. If YOLO11n can be loaded, detections are filtered to pedestrian, bicycle, car, motorcycle, bus, and truck classes and associated by the IoU tracker.
4. In each sampled frame, relevant road-user detections with centroid separation below 90 pixels produce a candidate observation. Repeated observations of the same tracked pair and zone within a five-second gap are grouped into an episode.
5. Detections, tracks, candidate events, episodes, analysis summaries, and advisory recommendations are written to SQLite. Dashboard endpoints expose results for review, zone screening, reports, and comparison.

If YOLO is unavailable, the video upload and API still work, but analysis reports that the detector is unavailable and produces no semantic detections or candidates.

### Live-camera workflow

The dashboard sends an authorized webcam index (for example, `0`) or RTSP/RTSPS stream URL to `POST /api/live/start`. The API worker samples frames and returns status/counters plus an MJPEG preview. Live session state is in memory and live candidate events are not written to the persistent event-episode history.

### API and workflow reference

Interactive API documentation is available at `http://127.0.0.1:8000/docs` while the backend runs. Main endpoint groups include:

| Workflow | Endpoints |
|---|---|
| Health and status | `GET /api/health`, `GET /api/models`, `GET /api/datasets` |
| Videos and analysis | `POST /api/upload`, `GET /api/videos`, `POST /api/analyze/{video_id}`, `GET /api/analyses`, `GET /api/analysis/{analysis_id}` |
| Candidate review and maps | `GET /api/events/{analysis_id}`, `PATCH /api/events/{event_id}/review`, `GET /api/heatmap/{analysis_id}` |
| Recommendations and reports | `GET /api/recommendations/{analysis_id}`, `GET /api/report/{analysis_id}` |
| Risk screening | `GET /api/risk-intelligence`, `POST /api/officer-alerts/evaluate`, `GET/PATCH /api/officer-alerts` |
| Planning and comparison | `GET /api/interventions`, `PUT /api/interventions/{id}`, `POST /api/prioritize`, `POST /api/compare` |
| Calibration and live camera | `POST /api/calibration/{video_id}`, `/api/live/*` session endpoints |

## 4. Setup and run

### Requirements

- Windows 11 (the provided scripts are PowerShell scripts).
- Python 3.11 and the Python Launcher (`py`).
- Node.js 20+ and npm.
- For actual detector inference: optional Ultralytics package and YOLO11n weights. Without these, the rest of the application runs but detection is unavailable.
- Internet access to install Python/npm packages and, optionally, download model weights. Normal local API use does not call an external AI service.

### Install dependencies

From PowerShell at the repository root:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\check_environment.ps1
.\scripts\install.ps1
```

The install script creates `backend\.venv`, installs `backend\requirements.txt`, and runs `npm ci` using the committed frontend lockfile. To install manually instead:

```powershell
py -3.11 -m venv backend\.venv
& .\backend\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\backend\.venv\Scripts\python.exe -m pip install -r .\backend\requirements.txt
Set-Location frontend
npm ci
Set-Location ..
```

### Configure environment variables

The available settings and defaults are:

| Variable | Default | Purpose |
|---|---|---|
| `ROADSENSE_DATA_DIR` | `<repository>\data` | Root for uploaded videos, generated reports, and `roadsense.db` |
| `MAX_UPLOAD_MB` | `500` | Maximum upload size |
| `SAMPLE_EVERY_SECONDS` | `1.0` | Sampling interval for recorded-video analysis |
| `ROADSENSE_MODEL` | `<repository>\models\yolo11n.pt` | Optional detector weights path |
| `VITE_API_URL` | `http://127.0.0.1:8000` | Frontend API base URL (frontend appends `/api`) |

`.env.example` documents backend variables, but the application does not load `.env` files automatically. Set variables in the PowerShell process before starting the corresponding service. For example:

```powershell
$env:MAX_UPLOAD_MB = "500"
$env:SAMPLE_EVERY_SECONDS = "1.0"
$env:ROADSENSE_MODEL = (Resolve-Path .\models\yolo11n.pt).Path
$env:VITE_API_URL = "http://127.0.0.1:8000"
```

Only set `ROADSENSE_MODEL` after the file exists. To use a custom data directory, set `ROADSENSE_DATA_DIR` to an absolute writable path before starting the backend.

### Database and data files

SQLite is configured in `backend/app/config.py`; no database server or credentials are required. By default the database is created at `data/roadsense.db`. The API creates the schema and default site on startup and applies additive startup updates to supported older schemas. Uploaded videos are stored in `data/uploads/`, and generated PDF/heatmap artifacts are stored in `data/outputs/`. These generated files and database contents are local runtime data and are ignored by Git.

### Start the application

Run both services in separate PowerShell windows from the repository root:

```powershell
.\scripts\start-backend.ps1
```

```powershell
.\scripts\start-frontend.ps1
```

Or run `.\start.ps1` to open both service windows. Then visit:

- Dashboard: <http://127.0.0.1:5173>
- API docs: <http://127.0.0.1:8000/docs>
- Health check: <http://127.0.0.1:8000/api/health>

To override `VITE_API_URL`, set it in the frontend process before running Vite; Vite reads it at startup/build time.

### Optional YOLO11n model setup

The detector is optional and is not bundled. Review the Ultralytics AGPL-3.0 obligations and licensing terms before installing or distributing an application that uses it. To install the pinned optional package and let Ultralytics download `yolo11n.pt` into `models/`:

```powershell
.\scripts\download_model.ps1
```

Alternatively, install `ultralytics==8.3.152` into `backend\.venv` and place a compatible `yolo11n.pt` at `models\yolo11n.pt` or configure `ROADSENSE_MODEL`. Verify the file and model licence independently. Model installation alone does not demonstrate detection accuracy; no repository evidence validates YOLO results on real road footage.

### Run tests and build

Backend tests:

```powershell
Set-Location backend
$env:PYTHONPATH = "."
.\.venv\Scripts\python.exe -m pytest -q
```

Frontend production build:

```powershell
Set-Location frontend
npm ci
npm run build
```

The tests cover API health, dataset/model status, upload validation and metadata, detector-unavailable analysis, PDF response, live-source validation, episode grouping, risk-intelligence/alert behavior, site defaults, and budget-prioritization logic. They are software checks, not a road-scene accuracy evaluation.

## 5. Data or components

### Repository components

| Path | Contents |
|---|---|
| `backend/app/` | FastAPI routes, configuration, SQLite access, vision/tracking, analysis, and live-camera logic |
| `backend/tests/` | Backend API and workflow tests |
| `frontend/src/` | React dashboard and styling |
| `datasets/manifest.json` | Candidate dataset register and status/terms notes; dataset assets are not included |
| `models/` | Place for locally obtained optional model weights; weights are not committed |
| `scripts/` | PowerShell environment, install, start, and model helper scripts |
| `data/` | Local runtime uploads and generated outputs; not source datasets |
| `docs/`, `ARCHITECTURE.md`, `INSTALLATION.md`, `TESTING.md`, `PRIVACY.md` | Supporting design, operating, privacy, and validation notes |

### Data sources and licensing

No road-video dataset is bundled or represented as downloaded. The manifest notes possible sources including IDD, COCO, BDD100K, VisDrone, and RDD2022, with access and licence cautions. Review each source's current terms directly before acquiring or using it; public availability does not grant redistribution rights. The optional Ultralytics model has separate licence obligations. See [datasets/README.md](datasets/README.md), [DATASET_MANIFEST.md](DATASET_MANIFEST.md), and [LICENSE](LICENSE).

### Known limitations

- YOLO inference requires optional package/weights and has not been validated on labelled road footage. The IoU tracker may switch IDs in dense scenes or under occlusion.
- Candidate generation is a fixed same-frame pixel threshold, not physical proximity or a validated near-miss classifier. No TTC/PET, speed, calibrated distance, or crash-risk prediction is calculated.
- Zone maps are normalized image-plane bins. They depend on stable camera framing and are not georeferenced risk maps.
- Before/after comparison is descriptive and lacks traffic-volume/exposure normalization; matching site labels do not prove camera, view, weather, or time-of-day equivalence.
- Live sessions and background analysis are in-process. Live observations are not persisted to the recorded-video episode history and sessions end when the API restarts.
- Calibration storage exists, but a complete UI workflow and independent surveyed validation are absent.
- Interventions, estimated costs, and priority scores are illustrative decision support; no standards compliance or local cost estimate is asserted.
- Authentication, role-based access, encrypted storage, privacy masking, retention controls, and hardened multi-user/production deployment are not implemented.
- PDF reports do not embed heatmap imagery or annotated source-video evidence.

### Future improvements

- Evaluate detector, tracker, and candidate behavior against permissioned, labelled footage; report class-wise precision/recall, identity switches, reviewer agreement, and operating conditions.
- Add validated camera calibration and exposure-aware comparisons, with confidence intervals and evidence links.
- Persist live events and move analysis into a durable job queue with operational monitoring.
- Add privacy controls, access management, configurable retention, and secure camera credential handling before any field deployment.
- Improve frontend code splitting to reduce the production JavaScript bundle warning.

## 6. Results

### Software verification performed for this README

- Backend: `14 passed, 1 warning` using the repository's existing pytest suite (Python environment in this workspace; 13.20 seconds). The warning is a Starlette/AnyIO deprecation warning.
- Frontend: `npm run build` completed successfully with Vite 6.1.0. Vite emitted a warning that the minified JavaScript chunk is over 500 kB; generated bundle size was 577.16 kB before gzip (165.38 kB gzip).

These results verify selected software paths only. They do **not** establish YOLO detection performance, real-world near-miss accuracy, camera operation in the field, safety impact, or production readiness. No labelled evaluation dataset or real-world accuracy results are present in the repository.

### Screenshots

No application screenshots are included in the repository. `bus.jpg` is a sample detector image, not a RoadSense AI dashboard screenshot.

## 7. Demo and pitch links

- Demo video: [ADD_GOOGLE_DRIVE_DEMO_LINK](ADD_GOOGLE_DRIVE_DEMO_LINK)
- Pitch video: [ADD_GOOGLE_DRIVE_PITCH_LINK](ADD_GOOGLE_DRIVE_PITCH_LINK)
- Idea document: [ADD_GOOGLE_DRIVE_IDEA_DOCUMENT_LINK](ADD_GOOGLE_DRIVE_IDEA_DOCUMENT_LINK)

## 8. Team

The repository does not identify individual team members, so no names or personal contributions are inferred here. The project-level implementation includes:

- **Backend and computer-vision workflow:** FastAPI API, video intake, optional detection/tracking integration, candidate/episode analysis, SQLite persistence, and PDF reporting.
- **Frontend and review workflow:** React dashboard views for video analysis, live monitoring, review, risk screening, alerts, and planning.
- **Documentation and validation:** setup, privacy, architecture, test guidance, and explicit reporting of implementation limits.

Add the actual participant names and map each person's contributions to the work above before submitting the team roster to judges.
