# Architecture and implementation status

The browser uploads a video to FastAPI. The backend validates the extension and OpenCV metadata, persists the file and metadata, creates an analysis row, then runs a sampled-frame detection job. If the optional YOLO package/weights are available, detections are filtered to road-user classes and associated by a lightweight IoU tracker. Same-frame centroids within a pixel threshold generate potential candidates. Results, tracks, candidates and recommendations are persisted in SQLite. ReportLab creates a PDF from persisted results.

## Deliberate safeguards

- No detections are fabricated when model loading fails.
- Pixel distances are explicitly labelled as pixels.
- No TTC/PET or speed values are produced.
- Candidate events require human review.
- Recommendations are advisory and standards status is unverified until checked by an engineer.
- Before/after report includes confounder/causality warning.

## Current implementation gaps

The frontend heatmap renders image-plane density maps from actual track centroids and candidate-event boxes; it is not a georeferenced road map. Calibration uses a basic homography fit but lacks robust outlier rejection and independent surveyed validation. The background task is in-process and is not durable across process crashes. The event rule is a simple same-frame threshold and should be validated against human labels before field use. Authentication, role-based access, privacy masking and secure multi-user deployment are not implemented.
