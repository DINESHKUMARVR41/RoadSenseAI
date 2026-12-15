import uuid, json
from contextlib import asynccontextmanager
from pathlib import Path
from datetime import datetime, timezone
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
import cv2, numpy as np
from .config import UPLOAD_DIR, OUTPUT_DIR, MAX_UPLOAD_MB
from .db import init_db, conn
from .vision import video_metadata
from .analysis import run_analysis, now
from .schemas import CalibrationIn, CompareIn, BudgetIn
from .live import start_session, get_session, stop_session, latest_jpeg, list_sessions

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
async def upload(file:UploadFile=File(...), site_id:str=Form('default-site')):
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
 with conn() as c:
  if not c.execute('SELECT 1 FROM sites WHERE id=?',(site_id,)).fetchone():
   raise HTTPException(400,'Unknown site_id. Create the site before uploading footage.')
  c.execute('INSERT INTO videos(id,filename,path,duration,fps,width,height,uploaded_at,site_id) VALUES(?,?,?,?,?,?,?,?,?)',(vid,file.filename,str(target),meta['duration'],meta['fps'],meta['width'],meta['height'],now(),site_id))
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
 with conn() as c: rows=c.execute('SELECT id,filename,duration,fps,width,height,uploaded_at,site_id FROM videos ORDER BY uploaded_at DESC').fetchall()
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
   r=c.execute('SELECT a.*,v.duration,v.site_id,v.width,v.height,v.filename FROM analyses a JOIN videos v ON a.video_id=v.id WHERE a.id=?',(aid,)).fetchone()
   if not r or not r['summary_json']: raise HTTPException(400,f'Analysis unavailable: {aid}')
   rows.append((dict(r),json.loads(r['summary_json'])))
  a,b=rows
  if a[0]['site_id'] != b[0]['site_id']:
   raise HTTPException(400,'Baseline and follow-up must belong to the same site. Confirm that the camera position and field of view are comparable.')
  ea=c.execute('SELECT COUNT(*) FROM events WHERE analysis_id=?',(data.baseline_analysis_id,)).fetchone()[0]
  eb=c.execute('SELECT COUNT(*) FROM events WHERE analysis_id=?',(data.followup_analysis_id,)).fetchone()[0]
  epa=c.execute('SELECT COUNT(*) FROM event_episodes WHERE analysis_id=?',(data.baseline_analysis_id,)).fetchone()[0]
  epb=c.execute('SELECT COUNT(*) FROM event_episodes WHERE analysis_id=?',(data.followup_analysis_id,)).fetchone()[0]
  za={r['zone_key']:r['n'] for r in c.execute('SELECT zone_key,COUNT(*) AS n FROM event_episodes WHERE analysis_id=? GROUP BY zone_key',(data.baseline_analysis_id,)).fetchall()}
  zb={r['zone_key']:r['n'] for r in c.execute('SELECT zone_key,COUNT(*) AS n FROM event_episodes WHERE analysis_id=? GROUP BY zone_key',(data.followup_analysis_id,)).fetchall()}
  da=max(a[0]['duration'] or 0,0.001); db=max(b[0]['duration'] or 0,0.001)
  result={'site_id':a[0]['site_id'],'baseline':{'events':ea,'episodes':epa,'duration_seconds':da,'candidate_events_per_minute':ea/(da/60),'zone_counts':za},'followup':{'events':eb,'episodes':epb,'duration_seconds':db,'candidate_events_per_minute':eb/(db/60),'zone_counts':zb},'rate_change_percent':((eb/(db/60)-ea/(da/60))/(ea/(da/60))*100) if ea else None,'warning':'Descriptive comparison only. Camera, traffic volume, weather, lighting and time-of-day differences can confound results; this does not establish causal crash reduction.'}
  cid=str(uuid.uuid4()); c.execute('INSERT INTO comparisons VALUES(?,?,?, ?,?)',(cid,data.baseline_analysis_id,data.followup_analysis_id,json.dumps(result),now()))
 return {'comparison_id':cid,**result}
@app.get('/api/report/{analysis_id}')
def report(analysis_id:str):
 try: from xml.sax.saxutils import escape; from reportlab.lib.pagesizes import A4; from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle; from reportlab.lib import colors; from reportlab.lib.styles import getSampleStyleSheet
 except ImportError: raise HTTPException(501,'Install reportlab to generate PDF reports')
 with conn() as c:
  a=c.execute('SELECT a.*,v.filename,v.duration,v.site_id,s.name AS site_name FROM analyses a JOIN videos v ON a.video_id=v.id LEFT JOIN sites s ON s.id=v.site_id WHERE a.id=?',(analysis_id,)).fetchone()
  if not a: raise HTTPException(404,'Analysis not found')
  ev=c.execute('SELECT timestamp,class_a,class_b,proximity_px,confidence,review_status FROM events WHERE analysis_id=?',(analysis_id,)).fetchall()
  eps=c.execute('SELECT zone_key,class_a,class_b,first_seen,last_seen,observation_count,confidence,review_status FROM event_episodes WHERE analysis_id=?',(analysis_id,)).fetchall()
  rec=c.execute('SELECT concern,intervention,priority,estimated_cost,standards_status FROM recommendations WHERE analysis_id=?',(analysis_id,)).fetchall()
 summary=json.loads(a['summary_json'] or '{}'); path=OUTPUT_DIR/f'{analysis_id}.pdf'; styles=getSampleStyleSheet(); story=[Paragraph('RoadSense AI — Intersection Safety Assessment',styles['Title']),Paragraph('From Near-Misses to Verified Fixes',styles['Heading2']),Spacer(1,12),Paragraph(f"Site: {escape(str(a['site_name'] or a['site_id'] or 'Unassigned'))}",styles['BodyText']),Paragraph(f"Video: {escape(str(a['filename']))} | Duration: {a['duration']:.1f}s",styles['BodyText']),Paragraph(f"Detector: {a['detector'] or 'not available'}",styles['BodyText']),Paragraph('Analysis summary',styles['Heading2'])]
 story.append(Table([['Metric','Value'],['Detections',summary.get('detection_count',0)],['Tracks',summary.get('track_count',0)],['Potential conflict candidates',summary.get('candidate_event_count',0)]],style=TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#123047')),('TEXTCOLOR',(0,0),(-1,0),colors.white),('GRID',(0,0),(-1,-1),.4,colors.grey),('PADDING',(0,0),(-1,-1),6)])))
 story += [Spacer(1,12),Paragraph('Potential conflict candidates (not confirmed near-misses)',styles['Heading2'])]
 story.append(Table([['Time (s)','Road users','Proximity (px)','Confidence','Review']]+[[f"{e['timestamp']:.2f}",f"{e['class_a']} / {e['class_b']}",f"{e['proximity_px']:.1f}",f"{e['confidence']:.2f}",e['review_status']] for e in ev[:100]],repeatRows=1))
 story += [Spacer(1,12),Paragraph('Grouped candidate episodes',styles['Heading2'])]
 story.append(Table([['Camera zone','Road users','Time span (s)','Observations','Confidence','Review']]+
   [[e['zone_key'],f"{e['class_a']} / {e['class_b']}",f"{e['first_seen']:.1f}–{e['last_seen']:.1f}",e['observation_count'],f"{e['confidence']:.2f}",e['review_status']] for e in eps[:100]],repeatRows=1))
 story += [Spacer(1,12),Paragraph('Advisory recommendations',styles['Heading2'])]
 for r in rec: story.append(Paragraph(f"<b>{r['priority'].upper()}: {r['concern']}</b><br/>{r['intervention']}<br/>Assumed planning cost: INR {r['estimated_cost']:,.0f}<br/>{r['standards_status']}",styles['BodyText'])); story.append(Spacer(1,8))
 story += [Spacer(1,12),Paragraph('Limitations: Pixel proximity is not physical distance. TTC/PET and speeds are not calculated without validated calibration and trajectory assumptions. Recommendations are advisory and require qualified engineer review. Candidate-event counts are not crash rates.',styles['Italic'])]
 SimpleDocTemplate(str(path),pagesize=A4).build(story)
 with conn() as c: c.execute('INSERT INTO reports VALUES(?,?,?,?)',(str(uuid.uuid4()),analysis_id,str(path),now()))
 return FileResponse(path,media_type='application/pdf',filename=f'RoadSense_{analysis_id[:8]}.pdf')


@app.post('/api/live/start')
def live_start(source: str):
    """Start a local webcam (source='0') or an authorised RTSP/RTSPS camera stream."""
    value=source.strip()
    if value.isdigit():
        camera_source=int(value)
    elif value.lower().startswith(('rtsp://','rtsps://')):
        camera_source=value
    else:
        raise HTTPException(400,"Source must be a camera index (for example 0) or an authorised rtsp:// / rtsps:// stream URL.")
    sid=start_session(camera_source)
    return {"session_id":sid,"status":"connecting","message":"Connecting to camera. The stream and detector status will update shortly."}

@app.get('/api/live/sessions')
def live_sessions():
    return list_sessions()

@app.get('/api/live/{session_id}')
def live_status(session_id:str):
    result=get_session(session_id)
    if not result: raise HTTPException(404,"Live session not found. Sessions are cleared when the API restarts.")
    return result

@app.post('/api/live/{session_id}/stop')
def live_stop(session_id:str):
    if not stop_session(session_id): raise HTTPException(404,"Live session not found.")
    return {"session_id":session_id,"status":"stopping"}

@app.get('/api/live/{session_id}/stream')
def live_stream(session_id:str):
    if not get_session(session_id): raise HTTPException(404,"Live session not found.")
    def frames():
        last=None
        while True:
            status=get_session(session_id)
            if not status or status["status"] in {"stopped","error","disconnected"}: break
            frame=latest_jpeg(session_id)
            if frame and frame is not last:
                last=frame
                yield b'--frame\r\nContent-Type: image/jpeg\r\nCache-Control: no-cache\r\n\r\n'+frame+b'\r\n'
            time.sleep(.05)
    import time
    return StreamingResponse(frames(),media_type='multipart/x-mixed-replace; boundary=frame')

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
def update_intervention(intervention_id:str,assumed_cost:float,expected_benefit:float|None=None,
                        feasibility:float|None=None,evidence_strength:float|None=None,complexity:float|None=None):
 if assumed_cost<0: raise HTTPException(400,'Cost must be non-negative')
 fields={'expected_benefit':expected_benefit,'feasibility':feasibility,'evidence_strength':evidence_strength,'complexity':complexity}
 if any(v is not None and not 0<=v<=5 for v in fields.values()): raise HTTPException(400,'Scoring inputs must be between 0 and 5.')
 with conn() as c:
  if not c.execute('SELECT 1 FROM interventions WHERE id=?',(intervention_id,)).fetchone(): raise HTTPException(404,'Intervention not found')
  updates={'assumed_cost':assumed_cost}; updates.update({k:v for k,v in fields.items() if v is not None})
  c.execute('UPDATE interventions SET '+','.join(k+'=?' for k in updates)+' WHERE id=?',(*updates.values(),intervention_id))
 return {'id':intervention_id,**updates,'status':'updated'}
@app.post('/api/prioritize')
def prioritize(data:BudgetIn):
    with conn() as c:
        rows=[dict(r) for r in c.execute('SELECT * FROM interventions').fetchall()]
    weights=data.weights or {'benefit':0.35,'feasibility':0.25,'evidence':0.25,'simplicity':0.15}
    keys={'benefit':'expected_benefit','feasibility':'feasibility','evidence':'evidence_strength','simplicity':'complexity'}
    if set(weights)!=set(keys) or any(v<0 for v in weights.values()) or sum(weights.values())<=0:
        raise HTTPException(400,'Weights must contain benefit, feasibility, evidence, simplicity with non-negative values.')
    total_weight=sum(weights.values()); weights={k:v/total_weight for k,v in weights.items()}
    for r in rows:
        if data.costs and str(r['id']) in data.costs:
            if data.costs[str(r['id'])]<0: raise HTTPException(400,'Intervention costs cannot be negative.')
            r['assumed_cost']=data.costs[str(r['id'])]
        simplicity=max(0,5-float(r['complexity'] or 3))
        raw=(float(r['expected_benefit'] or 0)*weights['benefit']+
             float(r['feasibility'] or 0)*weights['feasibility']+
             float(r['evidence_strength'] or 0)*weights['evidence']+
             simplicity*weights['simplicity'])
        r['priority_score']=round(raw/5*100,1)
    ranked=sorted(rows,key=lambda x:(-(x['priority_score']/max(x['assumed_cost'],1)), -x['priority_score']))
    selected=[]; remaining=data.budget
    for r in ranked:
        if r['assumed_cost']<=remaining:
            selected.append(r); remaining-=r['assumed_cost']
    return {'selected':selected,'not_selected':[r for r in rows if r not in selected],
        'total_assumed_cost':data.budget-remaining,'remaining_budget':remaining,
        'weights':weights,'formula':'100 × weighted average of benefit, feasibility, evidence strength and simplicity (5 − complexity), each rated 0–5; selection order uses priority_score / assumed_cost.',
        'warning':'Illustrative decision-support scores and planning costs only. Replace with local engineer assessments and authority/tender estimates.'}


# Persistent risk intelligence and officer review workflow.
@app.get('/api/sites')
def get_sites():
    with conn() as c:
        return [dict(r) for r in c.execute('SELECT * FROM sites ORDER BY name').fetchall()]

@app.post('/api/sites')
def create_site(name:str, location_label:str='Not specified'):
    name=name.strip()
    if not name or len(name)>120: raise HTTPException(400,'Site name must be 1-120 characters.')
    sid=str(uuid.uuid4())
    with conn() as c:
        c.execute('INSERT INTO sites(id,name,location_label,created_at) VALUES(?,?,?,?)',(sid,name,location_label[:200],now()))
    return {'id':sid,'name':name,'location_label':location_label}

@app.get('/api/risk-intelligence')
def risk_intelligence(site_id:str|None=None, min_confidence:float=0.25):
    if not 0<=min_confidence<=1: raise HTTPException(400,'min_confidence must be between 0 and 1')
    with conn() as c:
        where='WHERE e.confidence>=?'; args=[min_confidence]
        if site_id: where+=' AND e.site_id=?'; args.append(site_id)
        rows=c.execute('''SELECT e.site_id,s.name AS site_name,e.zone_key,
            COUNT(*) AS episode_count,COUNT(DISTINCT e.analysis_id) AS session_count,
            AVG(e.confidence) AS mean_confidence,MIN(e.first_seen) AS first_seen,
            MAX(e.last_seen) AS last_seen,GROUP_CONCAT(DISTINCT e.class_a || ' + ' || e.class_b) AS interaction_types
            FROM event_episodes e LEFT JOIN sites s ON s.id=e.site_id '''+where+'''
            GROUP BY e.site_id,e.zone_key ORDER BY episode_count DESC''',args).fetchall()
        total=c.execute('SELECT COUNT(*) FROM event_episodes e '+where,args).fetchone()[0]
        sites=c.execute('SELECT COUNT(DISTINCT site_id) FROM event_episodes').fetchone()[0]
        analyses_count=c.execute('SELECT COUNT(*) FROM analyses WHERE summary_json IS NOT NULL').fetchone()[0]
        alerts=c.execute("SELECT COUNT(*) FROM officer_alerts WHERE status NOT IN ('resolved','dismissed')").fetchone()[0]
    zones=[]
    for r in rows:
        d=dict(r); d['review_priority']='investigate' if d['episode_count']>=3 and d['session_count']>=2 else 'watch'
        zones.append(d)
    return {'sites_with_observations':sites,'completed_analyses':analyses_count,'candidate_episodes':total,
        'open_alerts':alerts,'zones':zones,
        'interpretation':'Repeated image-plane zones are screening signals only. Distinct analyses are used as a proxy for independent sessions; camera alignment and exposure must be checked before comparing sites.'}

@app.post('/api/officer-alerts/evaluate')
def evaluate_alerts(min_episodes:int=3,min_analyses:int=2,min_confidence:float=0.35):
    if min_episodes<2 or min_analyses<2 or not 0<=min_confidence<=1:
        raise HTTPException(400,'Require min_episodes >= 2, min_analyses >= 2 and confidence in [0,1].')
    created=[]
    with conn() as c:
        zones=c.execute('''SELECT site_id,zone_key,COUNT(*) AS n,COUNT(DISTINCT analysis_id) AS sessions,
            AVG(confidence) AS conf, GROUP_CONCAT(DISTINCT class_a || ' + ' || class_b) AS types
            FROM event_episodes WHERE confidence>=? GROUP BY site_id,zone_key
            HAVING n>=? AND sessions>=?''',(min_confidence,min_episodes,min_analyses)).fetchall()
        for z in zones:
            existing=c.execute("SELECT id FROM officer_alerts WHERE site_id=? AND zone_key=? AND status NOT IN ('resolved','dismissed')",(z['site_id'],z['zone_key'])).fetchone()
            if existing: continue
            aid=str(uuid.uuid4()); stamp=now()
            reason=f"{z['n']} candidate episodes across {z['sessions']} analyses; observed interaction categories: {z['types'] or 'unspecified'}. Requires human review."
            c.execute('''INSERT INTO officer_alerts(id,site_id,zone_key,status,reason,episode_count,analysis_count,confidence,created_at,updated_at)
                VALUES(?,?,?,'new',?,?,?,?,?,?)''',(aid,z['site_id'],z['zone_key'],reason,z['n'],z['sessions'],z['conf'],stamp,stamp))
            created.append(aid)
    return {'created_alert_ids':created,'created_count':len(created),'thresholds':{'min_episodes':min_episodes,'min_analyses':min_analyses,'min_confidence':min_confidence},
        'note':'Alerts are screening prompts, not verified hazards or confirmed near-misses.'}

@app.get('/api/officer-alerts')
def get_officer_alerts(status:str|None=None):
    with conn() as c:
        if status:
            return [dict(r) for r in c.execute('''SELECT a.*,s.name AS site_name FROM officer_alerts a
                LEFT JOIN sites s ON s.id=a.site_id WHERE a.status=? ORDER BY a.created_at DESC''',(status,)).fetchall()]
        return [dict(r) for r in c.execute('''SELECT a.*,s.name AS site_name FROM officer_alerts a
            LEFT JOIN sites s ON s.id=a.site_id ORDER BY a.created_at DESC''').fetchall()]

@app.patch('/api/officer-alerts/{alert_id}')
def update_officer_alert(alert_id:str,status:str,reviewer:str='local reviewer',resolution_note:str=''):
    allowed={'new','acknowledged','under_investigation','action_proposed','resolved','dismissed'}
    if status not in allowed: raise HTTPException(400,'Invalid alert status.')
    with conn() as c:
        cur=c.execute('UPDATE officer_alerts SET status=?,updated_at=?,reviewer=?,resolution_note=? WHERE id=?',
            (status,now(),reviewer[:120],resolution_note[:1000],alert_id))
        if not cur.rowcount: raise HTTPException(404,'Alert not found.')
    return {'id':alert_id,'status':status,'updated_at':now()}

@app.get('/api/event-episodes/{analysis_id}')
def event_episodes(analysis_id:str):
    with conn() as c:
        return [dict(r) for r in c.execute('SELECT * FROM event_episodes WHERE analysis_id=? ORDER BY first_seen',(analysis_id,)).fetchall()]


@app.patch('/api/event-episodes/{episode_id}/review')
def review_episode(episode_id:str,status:str):
    if status not in {'needs_review','reviewed_not_conflict','confirmed_conflict'}:
        raise HTTPException(400,'Invalid episode review status.')
    with conn() as c:
        cur=c.execute('UPDATE event_episodes SET review_status=? WHERE id=?',(status,episode_id))
        if not cur.rowcount: raise HTTPException(404,'Event episode not found.')
    return {'episode_id':episode_id,'review_status':status}
