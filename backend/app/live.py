"""In-process live camera monitor. Sessions are ephemeral and stop on API restart."""
import threading, time, uuid
from datetime import datetime, timezone
import cv2
import numpy as np
from .config import MODEL_PATH
from .vision import Detector, IoUTracker

_sessions = {}
_lock = threading.Lock()

def _utc():
    return datetime.now(timezone.utc).isoformat()

def _candidate_pairs(dets, threshold=90, pair_last_event=None, timestamp=None, cooldown=5.0):
    events=[]
    for i,a in enumerate(dets):
        for b in dets[i+1:]:
            if a["track_id"] == b["track_id"]:
                continue
            if "pedestrian" not in (a["class_name"], b["class_name"]) and "motorcycle" not in (a["class_name"], b["class_name"]):
                continue
            ax=(a["bbox"][0]+a["bbox"][2])/2; ay=(a["bbox"][1]+a["bbox"][3])/2
            bx=(b["bbox"][0]+b["bbox"][2])/2; by=(b["bbox"][1]+b["bbox"][3])/2
            dist=float(np.hypot(ax-bx, ay-by))
            pair_key=tuple(sorted((f"{a['class_name']}:{a['track_id']}",f"{b['class_name']}:{b['track_id']}")))
            event_time=timestamp if timestamp is not None else time.time()
            if dist < threshold and (pair_last_event is None or event_time-pair_last_event.get(pair_key,-1e9)>=cooldown):
                if pair_last_event is not None: pair_last_event[pair_key]=event_time
                events.append({"timestamp":round(event_time,2),"class_a":a["class_name"],"class_b":b["class_name"],
                    "track_a":a["track_id"],"track_b":b["track_id"],"proximity_px":round(dist,1),
                    "confidence":round(min(a["confidence"],b["confidence"]),3),
                    "review_status":"needs_review","note":"Same-frame pixel proximity candidate; not a confirmed near-miss."})
    return events

def _worker(sid, source):
    cap=None
    for attempt in range(3):
        cap=cv2.VideoCapture(source)
        if cap.isOpened(): break
        cap.release()
        with _lock:
            if sid in _sessions:
                _sessions[sid]["reconnect_attempts"]=attempt+1
                _sessions[sid]["status"]="reconnecting"
                _sessions[sid]["error"]=f"Camera open failed; retry {attempt+1}/3."
        time.sleep(0.5*(attempt+1))
    with _lock:
        s=_sessions.get(sid)
        if not s: cap.release(); return
        s["connected"]=bool(cap.isOpened())
        s["status"]="running" if cap.isOpened() else "error"
        if not cap.isOpened(): s["error"]="Camera stream could not be opened after 3 attempts. Check RTSP URL, network access and camera permissions."
    if not cap.isOpened():
        cap.release(); return
    detector=Detector(MODEL_PATH); tracker=IoUTracker(max_age=12)
    if detector.model is None:
        with _lock:
            _sessions[sid]["detector"]="unavailable"
            _sessions[sid]["error"]="YOLO model unavailable: install ultralytics and provide models/yolo11n.pt."
    else:
        with _lock: _sessions[sid]["detector"]=detector.name
    frame_no=0; last_infer=0.0; started=time.time(); pair_last_event={}
    try:
        while True:
            with _lock:
                s=_sessions.get(sid)
                if not s or s["stop"]: break
            ok,frame=cap.read()
            if not ok:
                # Network cameras can briefly stall; retry rather than spin.
                time.sleep(.15)
                with _lock:
                    if sid in _sessions: _sessions[sid]["read_failures"] += 1
                    if _sessions.get(sid,{}).get("read_failures",0)>40:
                        attempts=_sessions[sid].get("reconnect_attempts",0)
                        if attempts>=3:
                            _sessions[sid]["status"]="disconnected"
                            _sessions[sid]["error"]="Camera stream stopped delivering frames after 3 reconnect attempts."
                            break
                        _sessions[sid]["reconnect_attempts"]=attempts+1
                        _sessions[sid]["status"]="reconnecting"
                        _sessions[sid]["error"]=f"Stream stalled; reconnect attempt {attempts+1}/3."
                        _sessions[sid]["connected"]=False
                        _sessions[sid]["read_failures"]=0
                        cap.release()
                # Re-open outside the shared lock after a bounded backoff.
                with _lock:
                    reconnecting=_sessions.get(sid,{}).get("status")=="reconnecting"
                    should_stop=_sessions.get(sid,{}).get("stop",False)
                    attempt=_sessions.get(sid,{}).get("reconnect_attempts",0)
                if reconnecting:
                    if should_stop: break
                    time.sleep(min(2.0,0.5*attempt))
                    cap=cv2.VideoCapture(source)
                    with _lock:
                        if sid in _sessions:
                            if cap.isOpened():
                                _sessions[sid]["status"]="running"
                                _sessions[sid]["connected"]=True
                                _sessions[sid]["error"]=None
                            elif attempt>=3:
                                _sessions[sid]["status"]="disconnected"
                                _sessions[sid]["error"]="Unable to reopen camera after retries."
                continue
            frame_no += 1
            now=time.time()
            if detector.model is not None and now-last_infer >= 0.35:
                try:
                    raw=detector.detect(frame)
                    tracked=tracker.update(raw, now-started)
                    events=_candidate_pairs(tracked,pair_last_event=pair_last_event,timestamp=now-started)
                    for d in tracked:
                        x1,y1,x2,y2=map(int,d["bbox"])
                        cv2.rectangle(frame,(x1,y1),(x2,y2),(50,210,170),2)
                        cv2.putText(frame,f'{d["class_name"]} #{d["track_id"]} {d["confidence"]:.2f}',
                            (x1,max(18,y1-7)),cv2.FONT_HERSHEY_SIMPLEX,.48,(50,210,170),1,cv2.LINE_AA)
                    with _lock:
                        s=_sessions.get(sid)
                        if s:
                            s["detections"] += len(tracked); s["frames_analysed"] += 1
                            s["latest_detections"]=[{"class_name":d["class_name"],"track_id":d["track_id"],"confidence":round(d["confidence"],2)} for d in tracked]
                            s["events"] += len(events)
                            for e in events:
                                s["recent_events"].insert(0,e)
                            s["recent_events"]=s["recent_events"][:50]
                            s["last_inference_at"]=_utc()
                except Exception as exc:
                    with _lock:
                        if sid in _sessions: _sessions[sid]["error"]=f"Inference error: {exc}"
                last_infer=now
            # Resize stream for modest CPU/network use.
            h,w=frame.shape[:2]
            if w>960:
                frame=cv2.resize(frame,(960,int(h*960/w)))
            ok,jpg=cv2.imencode(".jpg",frame,[int(cv2.IMWRITE_JPEG_QUALITY),75])
            if ok:
                with _lock:
                    if sid in _sessions: _sessions[sid]["jpeg"]=jpg.tobytes()
            time.sleep(.01)
    finally:
        cap.release()
        with _lock:
            if sid in _sessions and _sessions[sid]["status"] in {"running","stopping"}:
                _sessions[sid]["status"]="stopped"
            if sid in _sessions: _sessions[sid]["connected"]=False

def start_session(source):
    sid=str(uuid.uuid4())
    session={"id":sid,"source_label":"Local camera" if isinstance(source,int) else "RTSP camera",
        "status":"connecting","connected":False,"stop":False,"started_at":_utc(),"detector":"loading",
        "frames_analysed":0,"detections":0,"events":0,"read_failures":0,"reconnect_attempts":0,"latest_detections":[],
        "recent_events":[],"last_inference_at":None,"jpeg":None,"error":None}
    with _lock: _sessions[sid]=session
    threading.Thread(target=_worker,args=(sid,source),daemon=True).start()
    return sid

def get_session(sid):
    with _lock:
        s=_sessions.get(sid)
        if not s: return None
        return {**{k:v for k,v in s.items() if k not in {"stop","jpeg"}}, "session_id":sid}

def stop_session(sid):
    with _lock:
        s=_sessions.get(sid)
        if not s: return False
        s["stop"]=True
        if s["status"] in {"connecting","running"}: s["status"]="stopping"
        return True

def latest_jpeg(sid):
    with _lock:
        s=_sessions.get(sid)
        return s.get("jpeg") if s else None

def list_sessions():
    with _lock:
        return [{**{k:v for k,v in s.items() if k not in {"stop","jpeg"}}, "session_id":s["id"]} for s in _sessions.values()]
