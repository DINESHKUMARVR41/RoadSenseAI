"""Optional YOLO adapter and lightweight IoU tracker. No semantic fallback is fabricated."""
from pathlib import Path
import cv2
import numpy as np

COCO_MAP={0:'pedestrian',1:'bicycle',2:'car',3:'motorcycle',5:'bus',7:'truck'}
class Detector:
 def __init__(self, model_path: Path):
  self.model=None; self.name='unavailable'
  try:
   from ultralytics import YOLO
   if model_path.exists(): self.model=YOLO(str(model_path))
   else: self.model=YOLO('yolo11n.pt')
   self.name='Ultralytics YOLO11n (COCO pretrained)'
  except Exception as exc: self.error=str(exc)
 def detect(self, frame):
  if self.model is None: return []
  results=self.model.predict(frame, imgsz=640, conf=0.25, device='cpu', verbose=False)
  out=[]
  for r in results:
   if r.boxes is None: continue
   for b in r.boxes:
    cls=int(b.cls.item())
    if cls not in COCO_MAP: continue
    x1,y1,x2,y2=[float(v) for v in b.xyxy[0].tolist()]
    out.append({'class_name':COCO_MAP[cls],'confidence':float(b.conf.item()),'bbox':[x1,y1,x2,y2]})
  return out

class IoUTracker:
 def __init__(self, max_distance=0.35, max_age=8):
  self.tracks={}; self.next_id=1; self.max_distance=max_distance; self.max_age=max_age
 @staticmethod
 def iou(a,b):
  xA=max(a[0],b[0]); yA=max(a[1],b[1]); xB=min(a[2],b[2]); yB=min(a[3],b[3])
  inter=max(0,xB-xA)*max(0,yB-yA); areaA=max(0,a[2]-a[0])*max(0,a[3]-a[1]); areaB=max(0,b[2]-b[0])*max(0,b[3]-b[1])
  return inter/(areaA+areaB-inter+1e-9)
 def update(self, detections, timestamp):
  assigned=set(); output=[]
  for d in detections:
   best=None; score=0
   for tid,t in self.tracks.items():
    if tid in assigned or t['class_name']!=d['class_name']: continue
    s=self.iou(t['bbox'],d['bbox'])
    if s>score: best,score=tid,s
   if best is not None and score>=self.max_distance: tid=best
   else: tid=self.next_id; self.next_id+=1; self.tracks[tid]={'class_name':d['class_name'],'bbox':d['bbox'],'last':timestamp,'first':timestamp,'points':[]}
   assigned.add(tid); t=self.tracks[tid]; t['bbox']=d['bbox']; t['last']=timestamp
   x=(d['bbox'][0]+d['bbox'][2])/2; y=(d['bbox'][1]+d['bbox'][3])/2; t['points'].append([timestamp,x,y])
   output.append({**d,'track_id':tid})
  self.tracks={k:v for k,v in self.tracks.items() if timestamp-v['last']<=self.max_age}
  return output

def video_metadata(path):
 cap=cv2.VideoCapture(str(path))
 if not cap.isOpened(): raise ValueError('Could not open video. Check its format and encoding.')
 fps=cap.get(cv2.CAP_PROP_FPS) or 0; frames=cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
 result={'duration':frames/fps if fps>0 else 0,'fps':fps,'width':int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),'height':int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))}
 cap.release(); return result

def process_video(path, model_path, sample_seconds=1.0):
    cap=cv2.VideoCapture(str(path))
    if not cap.isOpened():
        cap.release()
        raise ValueError('Could not open video for analysis.')
    detector=Detector(model_path); tracker=IoUTracker(); records=[]; tracks={}; frame_index=0
    fps=cap.get(cv2.CAP_PROP_FPS) or 25
    interval=max(1,int(fps*sample_seconds))
    if detector.model is None:
        cap.release()
        return {'detector':detector.name,'error':getattr(detector,'error','Model weights unavailable'),
                'detections':[],'tracks':[],'events':[],'processed_frames':0}
    events=[]
    try:
        while True:
            ok,frame=cap.read()
            if not ok: break
            if frame_index%interval==0:
                ts=frame_index/fps
                dets=tracker.update(detector.detect(frame),ts)
                frame_records=[]
                for d in dets:
                    x1,y1,x2,y2=d['bbox']
                    rec={'frame_time':ts,**d}; records.append(rec); frame_records.append(rec)
                    track=tracks.setdefault(d['track_id'],{'track_id':d['track_id'],'class_name':d['class_name'],
                        'first_seen':ts,'last_seen':ts,'points':[]})
                    track['last_seen']=ts
                    track['points'].append([ts,(x1+x2)/2,(y1+y2)/2])
                # Only compare detections from this sampled frame.
                for i,a in enumerate(frame_records):
                    for b in frame_records[i+1:]:
                        if a['track_id']==b['track_id']: continue
                        classes={a['class_name'],b['class_name']}
                        relevant=('pedestrian' in classes or 'motorcycle' in classes)
                        if not relevant: continue
                        ax=(a['bbox'][0]+a['bbox'][2])/2; ay=(a['bbox'][1]+a['bbox'][3])/2
                        bx=(b['bbox'][0]+b['bbox'][2])/2; by=(b['bbox'][1]+b['bbox'][3])/2
                        dist=float(np.hypot(ax-bx,ay-by))
                        if dist<90:
                            events.append({'timestamp':ts,'class_a':a['class_name'],'class_b':b['class_name'],
                                'track_a':a['track_id'],'track_b':b['track_id'],'proximity_px':dist,
                                'confidence':min(a['confidence'],b['confidence']),
                                'evidence':{'bbox_a':a['bbox'],'bbox_b':b['bbox'],
                                    'rule':'same sampled frame; centroid distance < 90 px'}})
            frame_index+=1
    finally:
        cap.release()
    return {'detector':detector.name,'error':None,'detections':records,'tracks':list(tracks.values()),
            'events':events,'processed_frames':frame_index//interval}
