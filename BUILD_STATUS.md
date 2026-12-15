# RoadSense AI — Build and Verification Status

Build snapshot: 13 December 2026

## Verified in the available development container

- Python source compiles with `compileall` under Python 3.13.5.
- Backend tests: **5 passed** using the container's already-installed FastAPI/OpenCV/NumPy/ReportLab packages.
- A generated short MP4 was accepted by the upload API and its metadata was extracted.
- The analysis endpoint ran with the optional detector absent and correctly returned zero semantic detections rather than inventing results.
- A PDF report was generated and returned successfully for that detector-unavailable analysis.
- Frontend JSX syntax parsed with zero TypeScript parser diagnostics.

## Not verified / not available in this environment

- The target Windows Python 3.11.7 setup was not executed; only Python 3.13.5 is installed here.
- `pip install` could not reach the package registry because this container had no DNS/network access. The backend tests used preinstalled libraries, not a fresh dependency install.
- `npm install` timed out because the package registry was unreachable. Therefore `npm run build` and browser-level frontend testing were not possible.
- Ultralytics and `yolo11n.pt` weights are not installed/downloaded. Real road-user detection, tracking quality, candidate-event quality and real-data heatmaps have not been demonstrated.
- No public datasets were downloaded. IDD requires account/terms acceptance; BDD100K is very large; VisDrone and RDD2022 require licence review before reuse/redistribution. Dataset URLs and cautions are in `datasets/manifest.json`.
- No real intersection CCTV clip was supplied, so no safety performance or engineering outcome is claimed.

## Acceptance checklist

| Requirement | Status |
|---|---|
| Backend API implementation | Implemented; exercised via tests |
| Video upload and metadata | Tested with generated MP4 |
| Video preview endpoint | Implemented; browser playback not verified |
| YOLO semantic detection | Optional integration implemented; model not present |
| Multi-object tracking | Lightweight IoU tracker implemented; not validated on labelled road footage |
| Candidate proximity events | Implemented as pixel-space heuristic; not validated and not a confirmed near-miss detector |
| Heatmap generation | Image-plane activity/candidate endpoints implemented; no real data available to verify visual output |
| Camera calibration | Homography API implemented; interactive point-picking UI and survey validation incomplete |
| Engineering recommendations | Rule-based advisory generator implemented; requires engineer review and standards verification |
| Editable intervention costs / budget prioritization | Implemented in UI/API |
| Before/after comparison | API and UI implemented; descriptive only, not causal |
| PDF report | Tested successfully |
| SQLite persistence | Implemented; upload/analysis/report exercised |
| Dataset register and acquisition notes | Implemented; datasets not downloaded |
| Backend tests | 5 passed |
| Frontend production build | Not verified (npm registry unavailable) |
| Windows 11 setup | Commands provided; not executed on the target laptop |

## Honest readiness assessment

**Status: working backend prototype and frontend source scaffold; not yet a fully verified hackathon submission.** The immediate blockers are installing frontend dependencies on the target machine, enabling the optional detector and testing it against permissioned intersection footage. Before making claims about near-misses or engineering impact, complete the validation protocol in `docs/validation.md` and obtain qualified engineer review.
