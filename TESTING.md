# Testing and validation

## Backend automated tests
From `backend/`:
```powershell
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH="."
pytest -q
```

Tests exercise API health, dataset manifest, optional model status, upload extension/metadata, no-detector analysis, PDF response, invalid live source, missing live session, risk-intelligence response, alert-threshold validation, missing alert review, default site, event episode grouping, and alert creation/review lifecycle.

## Frontend
From `frontend/`:
```powershell
npm ci
npm run build
```
A JSX/TSX syntax transpilation check is not equivalent to a Vite production build. If package installation cannot reach npm, record that as unverified.

## Field validation
Use permissioned and privacy-reviewed road footage. Label road-user boxes, classes, tracks and candidate interactions independently. Report class-wise precision/recall, tracking identity switches, candidate reviewer agreement, false-positive rates, and performance across lighting, occlusion and weather. Validate camera calibration with surveyed points and held-out residuals. Never infer safety impact from unlabelled clips or raw candidate counts.
