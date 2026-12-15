# RoadSense AI user guide

## 1. Set up a site
RoadSense currently creates a `Default monitoring site` automatically. Additional site records can be created with `POST /api/sites?name=...&location_label=...`. Uploads can be assigned a site using the `site_id` multipart form field.

## 2. Analyse recorded footage
1. Open Video intake.
2. Upload a fixed-camera recording.
3. Select the uploaded video and run analysis.
4. Inspect detections, tracks and candidate interactions.
5. Review each candidate. A reviewer can mark `needs_review`, `reviewed_not_conflict` or `confirmed_conflict`.
6. Open Heatmaps and Engineering actions for supporting observations.

## 3. Live CCTV
Open Live CCTV. Use `0` for the default webcam, another integer for a local camera index, or an authorised `rtsp://` / `rtsps://` URL. Start monitoring and use Stop monitoring when finished. Live sessions are in-memory, local-process sessions; they are not persisted to historical risk intelligence in this build.

## 4. Persistent risk screening
Complete analyses for the same site/camera with a stable camera view. The backend groups repeated sampled-frame observations into candidate episodes, then aggregates episodes by normalized 10×10 image-plane zone across distinct analyses. Open Risk intelligence and select Evaluate alert thresholds to create officer alerts. The default alert threshold is at least 3 episodes, 2 distinct analyses and 0.35 mean event confidence.

The number of distinct analyses is only a proxy for independent monitoring sessions. The application does not yet enforce a separate session/camera calibration identity. Camera movement can invalidate zone comparisons.

## 5. Officer alerts
Open Officer alerts and move each alert through New, Acknowledged, Under investigation, Action proposed, Resolved or Dismissed. Add reviewer/resolution details through the API. Alert creation does not mean a road hazard has been confirmed.

## 6. Budget planner
The catalogue costs and 0–5 scoring attributes are illustrative inputs. The score is a weighted 0–100 planning score using expected benefit, feasibility, evidence strength and simplicity (5 minus complexity). Selection is a greedy priority-score-per-cost heuristic, not an optimal procurement plan.

## 7. Before / after
Select baseline and follow-up completed analyses. The current comparison reports candidate events per video-minute. It does not normalize by traffic/pedestrian exposure and cannot establish causal crash reduction. Match camera position, time, weather, lighting and monitoring duration as closely as possible.

## 8. PDF report
Open an analysis and choose Download report. Reports summarize available analysis evidence and advisory recommendations. Confirm the contents and remove identifying footage before sharing externally.
