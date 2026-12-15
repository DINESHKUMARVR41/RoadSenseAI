# RoadSense AI — Build and Verification Status

Build snapshot: 15 December 2026 (local development container)

## Verified in this build

- Backend Python source compiles successfully with the container Python 3.13 runtime.
- Backend automated suite: **14 passed**.
- API health and dataset/model status endpoints tested.
- Generated MP4 upload, metadata extraction, no-detector analysis path and PDF response tested.
- PDF generation exercised through the API.
- Risk-intelligence empty-state API tested.
- Event episode temporal grouping tested with repeated same-track observations.
- Persistent-zone alert creation and acknowledgement lifecycle tested using synthetic database fixtures.
- Alert threshold validation and missing-record handling tested.
- Budget prioritisation tested for budget compliance and score explanation.
- React JSX source transpilation/syntax check: **0 diagnostics** using the installed TypeScript compiler.
- Uploaded sample videos, PDFs, and model-run output were removed from the distribution tree. No model weights or datasets are bundled.

## Implemented in source (not all field-verified)

- Local webcam and RTSP/RTSPS live camera start/status/preview/stop APIs, with bounded initial reconnect attempts and retries after stream stalls.
- CPU YOLO11n adapter and IoU tracker; model weights remain optional.
- Frame-sampled candidate proximity observations and conservative terminology.
- Temporal grouping into candidate event episodes; track IDs are scoped to one analysis.
- Site records and video-to-site association.
- Persistent candidate-episode aggregation by normalized 10×10 image-plane zone across distinct analysis IDs.
- Configurable officer alert thresholds and status lifecycle: new, acknowledged, under investigation, action proposed, resolved, dismissed.
- Editable intervention cost and scoring attributes through the API; weighted priority score and budget selection response.
- Same-site before/after comparison check, event/episode rates and zone counts; descriptive only.
- Existing heatmap endpoint, PDF endpoint, calibration endpoint and dataset manifest retained.
- Frontend risk-intelligence and officer-alert pages added; live state variables declared and API URL configurable through VITE_API_URL.
- Windows PowerShell setup, start and optional model download scripts added.
- Required project documentation added.

## Not verified / unavailable here

- **Frontend production build not completed.** `npm ci --offline` failed because package tarballs were not cached; an online install attempt did not complete within the execution window. The JSX syntax check is not a Vite build.
- Target Windows 11 / Python 3.11.7 environment was not available; backend tests used Python 3.13 in this container.
- YOLO11n package and `yolo11n.pt` weights are not installed. No real semantic object detections were verified in this build.
- No authorised webcam, USB camera or RTSP/RTSPS stream was available; connection, reconnect and sustained CPU performance are not field-verified.
- No labelled real road footage or public dataset assets were supplied/downloaded. No precision, recall, tracking accuracy, reviewer agreement, near-miss detection accuracy or safety impact is claimed.
- Live monitoring events are currently in-memory and are not written into the persistent event-episode database. Persistent risk intelligence currently applies to recorded-video analyses.
- Camera identity is represented by a site association only. There is no full camera registry/calibration identity or automatic camera-position-change detection. Distinct analysis IDs are a proxy for separate monitoring sessions.
- Zone aggregation is image-plane and depends on stable framing; it is not a geographic risk map. Exposure normalization by pedestrian/vehicle volume is not implemented.
- Candidate events remain same-frame pixel-proximity heuristics. Trajectory interaction dynamics, calibrated distance, TTC/PET and speed are not implemented.
- Before/after analysis requires the same site but does not prove the same camera, view, traffic exposure, weather or time-of-day. It reports descriptive candidate rates and does not infer causal crash reduction.
- PDF reports do not yet embed heatmap imagery or annotated source-video evidence.
- Engineering recommendations and catalogue costs are illustrative. No official IRC clauses or verified local estimates are asserted.
- Budget selection is a greedy score-per-cost heuristic, not an optimal constrained optimization. The UI edits costs; detailed score attributes and weights are API-level controls.
- Authentication, role-based permissions, encrypted storage, face/plate masking, automated retention/deletion, and production RTSP credential management are not implemented.
- The project `LICENSE` notice is an abbreviated AGPL-3.0 notice; obtain and include the complete official licence text and legal review before public distribution. Ultralytics use introduces AGPL-3.0 obligations unless separately licensed; review current vendor terms.

## Acceptance summary

| Area | Status |
|---|---|
| Existing backend and upload | Tested |
| SQLite additive migration | Implemented; tested through API startup |
| YOLO detection / tracking | Implemented; model absent, not verified |
| Live CCTV | Implemented; hardware/network not available |
| Persistent recorded-video risk intelligence | Implemented; synthetic grouping/alert tests passed |
| Live-to-persistent event history | Not implemented |
| Officer alert workflow | Implemented; lifecycle tested |
| Engineering recommendations | Basic advisory rules implemented |
| Budget planner | API score and greedy selection implemented; partial UI |
| Before/after | Descriptive same-site comparison implemented; exposure normalization missing |
| Heatmaps | Existing actual-data image-plane endpoint retained |
| PDF reports | Generated and tested; embedded heatmap/evidence images missing |
| Frontend source | JSX syntax checked |
| Frontend production build | Not verified |
| Windows installation | Scripts/docs supplied; not run on target Windows |
| Real-world road-safety validation | Not performed |

## Readiness statement

**Status: enhanced local research prototype, not a complete or deployment-ready road-safety product.** The backend tests pass, but the frontend production build, YOLO inference, camera hardware, real footage, exposure-normalized analysis, privacy controls and field validation remain outstanding. Do not use the current output as a confirmed near-miss detector, a crash-risk score, a statutory engineering assessment or evidence of crash reduction.
