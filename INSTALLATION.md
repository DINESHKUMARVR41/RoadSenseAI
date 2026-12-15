# Windows 11 installation

## Requirements
- Windows 11, Python 3.11.x, Node.js 20+ and npm.
- 8 GB RAM / CPU-only is supported for lightweight local development. Start with 1 sampled frame per second and lower the inference image size if necessary.
- A webcam, authorised RTSP/RTSPS feed, or recorded MP4/AVI/MOV/MKV video.
- Internet is needed only to install packages and optionally obtain YOLO weights. Runtime API calls do not require an external AI service.

## Install
From PowerShell in the project root:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\check_environment.ps1
.\scripts\install.ps1
```

## Start
```powershell
.\start.ps1
```
The script opens backend and frontend terminal windows. Open http://127.0.0.1:5173; API docs are at http://127.0.0.1:8000/docs.

## Optional YOLO11n
Read the Ultralytics licence note in README.md and BUILD_STATUS.md first. If the AGPL obligations are acceptable:
```powershell
.\scripts\download_model.ps1
```
The detector is optional. Without weights and the package, video metadata, storage, dashboards and APIs work, but no semantic detections are generated.

## Troubleshooting
- If PowerShell blocks scripts, use the process-scoped execution policy command above.
- If `py -3.11` is unavailable, install Python 3.11 and enable the Python Launcher.
- If port 8000 or 5173 is occupied, stop the conflicting process or update the backend/frontend configuration consistently.
- For RTSP, confirm the backend computer can reach the camera and obtain the exact stream path from the camera administrator. A camera web console URL is not an RTSP URL.
- Windows OpenCV codec support varies. Re-encode unsupported recordings to H.264 MP4.
