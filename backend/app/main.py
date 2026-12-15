import uuid, json
from contextlib import asynccontextmanager
from pathlib import Path
from datetime import datetime, timezone
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import cv2, numpy as np
from .config import UPLOAD_DIR, OUTPUT_DIR, MAX_UPLOAD_MB
from .db import init_db, conn
from .vision import video_metadata
from .analysis import run_analysis, now
from .schemas import CalibrationIn, CompareIn, BudgetIn

@asynccontextmanager
async def lifespan(app):
 init_db()
 yield

app=FastAPI(title='RoadSense AI API',version='1.0.0',description='Evidence-led intersection safety assessment; advisory only.',lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=['http://localhost:5173','http://127.0.0.1:5173'],allow_credentials=True,allow_methods=['*'],allow_headers=['*'])
@app.get('/api/health')
def health():
 return {'status':'ok','service':'RoadSense AI','database':'sqlite','max_upload_mb':MAX_UPLOAD_MB}
@app.post('/api/upload')
async def upload(file:UploadFile=File(...)):
 ext=Path(file.filename or '').suffix.lower()
 if ext not in {'.mp4','.avi','.mov','.mkv'}: raise HTTPException(400,'Unsupported video format. Upload MP4, AVI, MOV or MKV.')
 vid=str(uuid.uuid4()); target=UPLOAD_DIR/f'{vid}{ext}'; size=0
 try:
  with target.open('wb') as out:
   while chunk:=await file.read(1024*1024):
    size+=len(chunk)
    if size>MAX_UPLOAD_MB*1024*1024: raise HTTPException(413,f'File exceeds {MAX_UPLOAD_MB} MB limit.')
    out.write(chunk)
  meta=video_metadata(target)
 except Exception as e:
  target.unlink(missing_ok=True)
  if isinstance(e,HTTPException): raise
  raise HTTPException(400,str(e))
 with conn() as c: c.execute('INSERT INTO videos VALUES(?,?,?,?,?,?,?,?)',(vid,file.filename,str(target),meta['duration'],meta['fps'],meta['width'],meta['height'],now()))
 return {'video_id':vid,'filename':file.filename,**meta,'size_bytes':size}
@app.get('/api/video/{video_id}')
def video_file(video_id:str):
 with conn() as c: v=c.execute('SELECT path,filename FROM videos WHERE id=?',(video_id,)).fetchone()
 if not v: raise HTTPException(404,'Video not found')
 path=Path(v['path'])
 if not path.exists(): raise HTTPException(404,'Stored video file is missing')
 suffix=path.suffix.lower(); media={'.mp4':'video/mp4','.mov':'video/quicktime','.avi':'video/x-msvideo','.mkv':'video/x-matroska'}.get(suffix,'application/octet-stream')
 return FileResponse(path,media_type=media,filename=v['filename'])
@app.get('/api/videos')
def videos():
 with conn() as c: rows=c.execute('SELECT * FROM videos ORDER BY uploaded_at DESC').fetchall()
 return [dict(r) for r in rows]
@app.post('/api/analyze/{video_id}')
def analyze(video_id:str,background:BackgroundTasks):
 with conn() as c:
  v=c.execute('SELECT * FROM videos WHERE id=?',(video_id,)).fetchone()
  if not v: raise HTTPException(404,'Video not found')
  aid=str(uuid.uuid4()); c.execute('INSERT INTO analyses(id,video_id,status,started_at) VALUES(?,?,?,?)',(aid,video_id,'processing',now()))
 background.add_task(run_analysis,aid,video_id,v['path'])
 return {'analysis_id':aid,'status':'processing'}
@app.get('/api/analyses')
def analyses():
 with conn() as c: rows=c.execute('SELECT a.id,a.video_id,a.status,a.detector,a.started_at,a.completed_at,v.filename FROM analyses a JOIN videos v ON a.video_id=v.id ORDER BY a.started_at DESC').fetchall()
 return [dict(r) for r in rows]
@app.get('/api/analysis/{analysis_id}')
def analysis(analysis_id:str):
 with conn() as c: r=c.execute('SELECT a.*,v.filename,v.duration,v.fps,v.width,v.height FROM analyses a JOIN videos v ON a.video_id=v.id WHERE a.id=?',(analysis_id,)).fetchone()
 if not r: raise HTTPException(404,'Analysis not found')
 d=dict(r); d['summary']=json.loads(d.pop('summary_json')) if d.get('summary_json') else None; return d
@app.get('/api/events/{analysis_id}')
def events(analysis_id:str):
 with conn() as c: rows=c.execute('SELECT * FROM events WHERE analysis_id=? ORDER BY timestamp',(analysis_id,)).fetchall()
 return [dict(r) for r in rows]
@app.patch('/api/events/{event_id}/review')
def review_event(event_id:str,status:str):
 if status not in {'needs_review','reviewed_not_conflict','confirmed_conflict'}: raise HTTPException(400,'Invalid review status')
 with conn() as c:
  cur=c.execute('UPDATE events SET review_status=? WHERE id=?',(status,event_id))
  if not cur.rowcount: raise HTTPException(404,'Event not found')
 return {'event_id':event_id,'review_status':status}
@app.get('/api/recommendations/{analysis_id}')
def recommendations(analysis_id:str):
 with conn() as c: rows=c.execute('SELECT * FROM recommendations WHERE analysis_id=?',(analysis_id,)).fetchall()
 return [dict(r) for r in rows]
@app.post('/api/calibration/{video_id}')
def calibrate(video_id:str,data:CalibrationIn):
 if len(data.image_points)!=len(data.world_points): raise HTTPException(400,'Image and ground-plane point counts must match')
 src=np.array(data.image_points,dtype=np.float32); dst=np.array(data.world_points,dtype=np.float32)
 H,mask=cv2.findHomography(src,dst,method=0)
 if H is None: raise HTTPException(400,'Calibration points are degenerate')
 projected=cv2.perspectiveTransform(src.reshape(-1,1,2),H).reshape(-1,2); err=float(np.sqrt(np.mean(np.sum((projected-dst)**2,axis=1))))
 with conn() as c:
  if not c.execute('SELECT 1 FROM videos WHERE id=?',(video_id,)).fetchone(): raise HTTPException(404,'Video not found')
  c.execute('INSERT INTO calibrations(video_id,image_points_json,world_points_json,homography_json,reprojection_error,created_at) VALUES(?,?,?,?,?,?)',(video_id,json.dumps(data.image_points),json.dumps(data.world_points),json.dumps(H.tolist()),err,now()))
 return {'status':'stored','reprojection_error':err,'warning':'A low reprojection error does not validate camera geometry, lens distortion, road planarity or measurement accuracy.'}
@app.post('/api/compare')
def compare(data:CompareIn):
 with conn() as c:
  rows=[]
  for aid in (data.baseline_analysis_id,data.followup_analysis_id):
   r=c.execute('SELECT a.*,v.duration FROM analyses a JOIN videos v ON a.video_id=v.id WHERE a.id=?',(aid,)).fetchone()
   if not r or not r['summary_json']: raise HTTPException(400,f'Analysis unavailable: {aid}')
   rows.append((dict(r),json.loads(r['summary_json'])))
  a,b=rows
  ea=c.execute('SELECT COUNT(*) FROM events WHERE analysis_id=?',(data.baseline_analysis_id,)).fetchone()[0]
  eb=c.execute('SELECT COUNT(*) FROM events WHERE analysis_id=?',(data.followup_analysis_id,)).fetchone()[0]
  da=max(a[0]['duration'] or 0,0.001); db=max(b[0]['duration'] or 0,0.001)
  result={'baseline':{'events':ea,'duration_seconds':da,'candidate_events_per_minute':ea/(da/60)},'followup':{'events':eb,'duration_seconds':db,'candidate_events_per_minute':eb/(db/60)},'rate_change_percent':((eb/(db/60)-ea/(da/60))/(ea/(da/60))*100) if ea else None,'warning':'Descriptive comparison only. Camera, traffic volume, weather, lighting and time-of-day differences can confound results; this does not establish causal crash reduction.'}
  cid=str(uuid.uuid4()); c.execute('INSERT INTO comparisons VALUES(?,?,?, ?,?)',(cid,data.baseline_analysis_id,data.followup_analysis_id,json.dumps(result),now()))
 return {'comparison_id':cid,**result}
@app.get('/api/report/{analysis_id}')
def report(analysis_id:str):
 try: from reportlab.lib.pagesizes import A4; from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle; from reportlab.lib import colors; from reportlab.lib.styles import getSampleStyleSheet
 except ImportError: raise HTTPException(501,'Install reportlab to generate PDF reports')
 with conn() as c:
  a=c.execute('SELECT a.*,v.filename,v.duration FROM analyses a JOIN videos v ON a.video_id=v.id WHERE a.id=?',(analysis_id,)).fetchone()
  if not a: raise HTTPException(404,'Analysis not found')
  ev=c.execute('SELECT timestamp,class_a,class_b,proximity_px,confidence,review_status FROM events WHERE analysis_id=?',(analysis_id,)).fetchall()
  rec=c.execute('SELECT concern,intervention,priority,estimated_cost,standards_status FROM recommendations WHERE analysis_id=?',(analysis_id,)).fetchall()
 summary=json.loads(a['summary_json'] or '{}'); path=OUTPUT_DIR/f'{analysis_id}.pdf'; styles=getSampleStyleSheet(); story=[Paragraph('RoadSense AI — Intersection Safety Assessment',styles['Title']),Paragraph('From Near-Misses to Verified Fixes',styles['Heading2']),Spacer(1,12),Paragraph(f"Video: {a['filename']} | Duration: {a['duration']:.1f}s",styles['BodyText']),Paragraph(f"Detector: {a['detector'] or 'not available'}",styles['BodyText']),Paragraph('Analysis summary',styles['Heading2'])]
 story.append(Table([['Metric','Value'],['Detections',summary.get('detection_count',0)],['Tracks',summary.get('track_count',0)],['Potential conflict candidates',summary.get('candidate_event_count',0)]],style=TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#123047')),('TEXTCOLOR',(0,0),(-1,0),colors.white),('GRID',(0,0),(-1,-1),.4,colors.grey),('PADDING',(0,0),(-1,-1),6)])))
 story += [Spacer(1,12),Paragraph('Potential conflict candidates (not confirmed near-misses)',styles['Heading2'])]
 story.append(Table([['Time (s)','Road users','Proximity (px)','Confidence','Review']]+[[f"{e['timestamp']:.2f}",f"{e['class_a']} / {e['class_b']}",f"{e['proximity_px']:.1f}",f"{e['confidence']:.2f}",e['review_status']] for e in ev[:100]],repeatRows=1))
 story += [Spacer(1,12),Paragraph('Advisory recommendations',styles['Heading2'])]
 for r in rec: story.append(Paragraph(f"<b>{r['priority'].upper()}: {r['concern']}</b><br/>{r['intervention']}<br/>Assumed planning cost: INR {r['estimated_cost']:,.0f}<br/>{r['standards_status']}",styles['BodyText'])); story.append(Spacer(1,8))
 story += [Spacer(1,12),Paragraph('Limitations: Pixel proximity is not physical distance. TTC/PET and speeds are not calculated without validated calibration and trajectory assumptions. Recommendations are advisory and require qualified engineer review. Candidate-event counts are not crash rates.',styles['Italic'])]
 SimpleDocTemplate(str(path),pagesize=A4).build(story)
 with conn() as c: c.execute('INSERT INTO reports VALUES(?,?,?,?)',(str(uuid.uuid4()),analysis_id,str(path),now()))
 return FileResponse(path,media_type='application/pdf',filename=f'RoadSense_{analysis_id[:8]}.pdf')
@app.get('/api/datasets')
def datasets():
 p=Path(__file__).resolve().parents[2]/'datasets'/'manifest.json'; return json.loads(p.read_text())
@app.get('/api/models')
def models():
 from .config import MODEL_PATH
 return {'configured_model_path':str(MODEL_PATH),'weights_present':MODEL_PATH.exists(),'recommended':'YOLO11n COCO pretrained via Ultralytics','license':'AGPL-3.0; keep the full application AGPL-compliant or obtain a separate licence','status':'ready' if MODEL_PATH.exists() else 'optional weights absent; detector will report unavailable'}
@app.get('/api/heatmap/{analysis_id}')
def heatmap(analysis_id:str,kind:str='activity'):
 if kind not in {'activity','candidates'}: raise HTTPException(400,'kind must be activity or candidates')
 with conn() as c:
  a=c.execute('SELECT v.width,v.height FROM analyses x JOIN videos v ON x.video_id=v.id WHERE x.id=?',(analysis_id,)).fetchone()
  if not a: raise HTTPException(404,'Analysis not found')
  if kind=='activity':
   rows=c.execute('SELECT points_json FROM tracks WHERE analysis_id=?',(analysis_id,)).fetchall()
   points=[(p[1],p[2]) for row in rows for p in json.loads(row['points_json'])]
  else:
   rows=c.execute('SELECT evidence_json FROM events WHERE analysis_id=?',(analysis_id,)).fetchall()
   points=[]
   for row in rows:
    e=json.loads(row['evidence_json']);
    for key in ('bbox_a','bbox_b'):
     b=e.get(key)
     if b: points.append(((b[0]+b[2])/2,(b[1]+b[3])/2))
 if not points: raise HTTPException(404,'No spatial observations available for this heatmap')
 width=max(1,min(int(a['width']),1920)); height=max(1,min(int(a['height']),1080))
 heat=np.zeros((height,width),dtype=np.float32)
 for x,y in points:
  x=int(max(0,min(width-1,x*width/max(1,a['width'])))); y=int(max(0,min(height-1,y*height/max(1,a['height']))))
  cv2.circle(heat,(x,y),18,1,-1)
 heat=cv2.GaussianBlur(heat,(0,0),sigmaX=22,sigmaY=22)
 if float(heat.max())>0: heat=heat/heat.max()
 colored=cv2.applyColorMap((heat*255).astype(np.uint8),cv2.COLORMAP_JET)
 path=OUTPUT_DIR/f'{analysis_id}_{kind}_heatmap.png'; cv2.imwrite(str(path),colored)
 return FileResponse(path,media_type='image/png',filename=f'{kind}_heatmap.png')
@app.get('/api/interventions')
def interventions():
 with conn() as c: return [dict(r) for r in c.execute('SELECT * FROM interventions').fetchall()]
@app.put('/api/interventions/{intervention_id}')
def update_intervention(intervention_id:str,assumed_cost:float):
 if assumed_cost<0: raise HTTPException(400,'Cost must be non-negative')
 with conn() as c:
  cur=c.execute('UPDATE interventions SET assumed_cost=? WHERE id=?',(assumed_cost,intervention_id))
  if not cur.rowcount: raise HTTPException(404,'Intervention not found')
 return {'id':intervention_id,'assumed_cost':assumed_cost,'status':'updated'}
@app.post('/api/prioritize')
def prioritize(data:BudgetIn):
 with conn() as c: rows=[dict(r) for r in c.execute('SELECT * FROM interventions ORDER BY assumed_cost').fetchall()]
 for r in rows:
  if data.costs and str(r['id']) in data.costs: r['assumed_cost']=data.costs[str(r['id'])]
 selected=[]; remaining=data.budget
 for r in sorted(rows,key=lambda x:(x['assumed_cost'],x['name'])):
  if r['assumed_cost']<=remaining: selected.append(r); remaining-=r['assumed_cost']
 return {'selected':selected,'not_selected':[r for r in rows if r not in selected],'total_assumed_cost':data.budget-remaining,'remaining_budget':remaining,'warning':'Illustrative planning estimates only; replace with local authority/tender estimates.'}
