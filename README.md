# RoadSense AI — From Near-Misses to Verified Fixes

RoadSense AI is a local-first research prototype for turning intersection video into road-user observations, potential proximity candidates, advisory engineering actions and descriptive before/after comparisons.

## Important scope and safety statements

- A pixel-space proximity pair is a **potential conflict candidate**, not a confirmed near-miss.
- TTC/PET, physical distances and speeds are withheld unless calibration and trajectory assumptions are validated. This initial release does not calculate TTC/PET.
- Recommendations are advisory and require a qualified engineer and local authority approval.
- Before/after differences are descriptive, not causal crash-reduction evidence.
- Dashboard values come from persisted analysis data; no sample performance metrics are preloaded.
- Without the optional YOLO weights/package, video upload, storage and API operation still work, but semantic detections are explicitly unavailable. No motion-detection substitute is used.

## Architecture

- Frontend: React 18, Vite, Recharts, Lucide.
- Backend: FastAPI, SQLite, OpenCV, NumPy, Pydantic, ReportLab.
- CV: optional Ultralytics YOLO11n COCO model; CPU inference; IoU tracker.
- Analysis: frame sampling, track centroids, same-frame pixel-proximity candidate rule.

## Windows 11 setup (Python 3.11)

Open PowerShell in the repository root:

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second PowerShell window:

```powershell
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173. API docs: http://127.0.0.1:8000/docs.

## Optional detector

The project can be run without the detector, but detections will remain unavailable. To enable YOLO11n:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pip install ultralytics==8.3.152
```

Place `yolo11n.pt` in `models/` or allow Ultralytics to fetch it on first use. The model package and weights are AGPL-3.0 by default. If using this route, comply with AGPL-3.0 for the complete corresponding application or obtain a separate licence. See https://www.ultralytics.com/license. Model weights are not committed to this repository.

## API endpoints

- `GET /api/health`
- `POST /api/live/start?source=rtsp://...` — start an authorised RTSP/RTSPS camera or local webcam index (`0`)
- `GET /api/live/sessions`, `GET /api/live/{session_id}` — live session status and counters
- `GET /api/live/{session_id}/stream` — annotated MJPEG preview
- `POST /api/live/{session_id}/stop` — stop monitoring
- `POST /api/upload`
- `GET /api/videos`
- `GET /api/video/{video_id}` (preview/stream)
- `GET /api/analyses`
- `POST /api/analyze/{video_id}`
- `GET /api/analysis/{analysis_id}`
- `GET /api/events/{analysis_id}`
- `PATCH /api/events/{event_id}/review?status=...`
- `GET /api/heatmap/{analysis_id}?kind=activity|candidates`
- `PATCH /api/events/{event_id}/review?status=reviewed_not_conflict`
- `GET /api/recommendations/{analysis_id}`
- `POST /api/calibration/{video_id}`
- `POST /api/compare`
- `GET /api/report/{analysis_id}`
- `GET /api/datasets`
- `GET /api/models`
- `GET /api/interventions`, `PUT /api/interventions/{id}?assumed_cost=...`, `POST /api/prioritize`


## Live CCTV monitoring

The dashboard includes a **Live CCTV** page. It can connect to:
- An authorised RTSP/RTSPS IP-camera stream, entered as its full stream URL.
- A webcam attached to the computer, using camera index `0` (or another local index).

Start the backend, open **Live CCTV**, enter the stream source and choose **Connect camera**. The page displays an annotated MJPEG feed, frame/detection counters, recent detections and same-frame pixel-proximity candidates. Choose **Stop monitoring** to end the session.

Important operational limits:
- The camera must be reachable from the computer running the FastAPI backend. A camera's web-admin URL is not necessarily its RTSP stream URL; obtain the correct stream path and authorised credentials from the camera administrator.
- Live sessions are in-memory and stop when the API process restarts. This is a prototype, not a hardened always-on service.
- The optional YOLO11n package and weights must be installed for semantic detection. Without them, the video feed can connect but object detections remain unavailable.
- The current CPU pipeline performs inference on a throttled subset of frames. It is not guaranteed to process every camera frame or meet real-time service-level requirements.
- Same-frame proximity is only a candidate event in image pixels. It is not a confirmed near-miss, physical distance, TTC/PET, speed or crash prediction.
- Do not expose RTSP URLs publicly. Camera credentials are submitted to the local API to open the stream; use only on a trusted local network, and avoid sharing logs or screenshots containing credentials.
- Obtain written permission, follow applicable privacy/data-protection requirements, and secure the host/network before any field deployment.

## Data and licensing

See [datasets/manifest.json](datasets/manifest.json). Dataset assets are intentionally not included. IDD requires registration and acceptance of terms. COCO annotations are CC BY 4.0 while source images retain their own rights. BDD100K has dataset-specific UC Regents terms and is too large for routine local use. VisDrone rights must be confirmed with authors before reuse. RDD2022 India is an optional road-damage resource; review original terms before use. Do not infer redistribution rights from public availability.

## Validation

Run backend tests:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH="."
pytest -q
```

Run frontend production build:

```powershell
cd frontend
npm install
npm run build
```

Tests cover API health, manifest loading, model status and upload extension validation. They do not establish detection precision/recall, tracking identity-switch rate, candidate reviewer agreement or calibration accuracy. Those require labelled local footage and a documented evaluation protocol.

## Manual validation protocol

1. Obtain permissioned, privacy-reviewed fixed-camera footage.
2. Annotate road users and track identities on a representative sample.
3. Measure class-wise precision/recall and confidence calibration against independent labels.
4. Review candidate events with at least two trained reviewers; report agreement and disagreements.
5. Calibrate the camera using surveyed ground-plane points; validate on held-out check points and document residuals.
6. Test sensitivity to frame sampling, occlusion, lighting, rain and camera movement.
7. Compare footage only under documented camera/time/weather/traffic conditions.
8. Have a qualified traffic/civil engineer review every proposed intervention and applicable current IRC/authority requirements.

## Standards references

The project does not encode exact IRC clauses or dimensions. The pedestrian-facilities publication has a second revision identified as IRC:103-2022. Confirm the currently applicable editions and clauses of IRC:103, IRC:35 and IRC:67 from Indian Roads Congress / competent authority publications before making compliance claims.

## Limitations

- Initial tracker is IoU-based and can switch identities in dense/occluded traffic.
- Candidate proximity uses a configurable pixel threshold, not metres.
- Heatmaps are image-plane density visualizations from actual track centroids; they are not georeferenced and do not identify accident blackspots.
- Calibration endpoint stores a homography and reprojection residual but does not prove valid camera geometry; the initial UI does not yet expose the calibration point-picking workflow.
- The intervention catalogue has editable illustrative costs, not verified local estimates.
- Before/after comparison is event-rate-per-video-minute only; it does not normalize by traffic volume or exposure.
- Camera point-picking calibration, annotated detection-box video export, robust tracker evaluation, user authentication and privacy masking remain incomplete.
- Frontend production build has not been verified in this environment because npm package installation could not reach the package registry.

## Repository layout

```text
backend/       FastAPI app, processing pipeline, tests
frontend/      React/Vite dashboard
datasets/      dataset manifest and licence notes
models/        optional local model weights (not committed)
scripts/       Windows setup/model helper scripts
docs/          design and validation notes
data/          generated at runtime; ignored by git
```

## Licence

The RoadSense AI project code is offered under AGPL-3.0 in this prototype distribution. Third-party models and datasets retain their own terms. See `LICENSE`.


## Additional implementation: persistent risk screening and officer alerts

- Uploads can be assigned to a site using `site_id` as a multipart form field. A default site is created automatically; create distinct site records for separate camera locations.
- Repeated observations for the same tracked pair and normalized camera zone are grouped into time-separated candidate episodes (5-second grouping gap).
- `GET /api/risk-intelligence` aggregates candidate episodes by site and 10×10 normalized image-plane zone.
- `POST /api/officer-alerts/evaluate` applies configurable thresholds (default 3 episodes, 2 distinct analyses, minimum confidence 0.35).
- `GET /api/officer-alerts` and `PATCH /api/officer-alerts/{id}?status=...` support the local review queue.
- Budget priority score: weighted 0–100 decision-support score from expected benefit, feasibility, evidence strength and simplicity (5 minus complexity); chosen items are selected greedily by score per assumed cost. The inputs and output are illustrative, not verified engineering or financial outcomes.

## Documentation and scripts

- [INSTALLATION.md](INSTALLATION.md)
- [USER_GUIDE.md](USER_GUIDE.md)
- [BUILD_STATUS.md](BUILD_STATUS.md)
- [DATASET_MANIFEST.md](DATASET_MANIFEST.md)
- [PRIVACY.md](PRIVACY.md)
- [ARCHITECTURE.md](ARCHITECTURE.md)
- [TESTING.md](TESTING.md)

Run `.\scripts\install.ps1` once and `.\start.ps1` to start both local applications.
