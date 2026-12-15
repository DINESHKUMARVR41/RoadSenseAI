import uuid, json
from datetime import datetime, timezone
from collections import Counter
from .db import conn
from .config import MODEL_PATH, SAMPLE_EVERY_SECONDS
from .vision import process_video

def now(): return datetime.now(timezone.utc).isoformat()
def run_analysis(analysis_id, video_id, path):
 result=process_video(path,MODEL_PATH,SAMPLE_EVERY_SECONDS)
 counts=Counter(d['class_name'] for d in result['detections'])
 summary={'detector':result['detector'],'detector_error':result['error'],'processed_frames':result['processed_frames'],'detection_count':len(result['detections']),'class_counts':dict(counts),'track_count':len(result['tracks']),'candidate_event_count':len(result['events']),'duration_seconds':0,'mode':'real_cv' if result['detector']!='unavailable' else 'detector_unavailable'}
 with conn() as c:
  c.execute('UPDATE analyses SET status=?,detector=?,completed_at=?,summary_json=? WHERE id=?',('completed' if result['error'] is None else 'completed_with_warning',result['detector'],now(),json.dumps(summary),analysis_id))
  c.executemany('INSERT INTO detections(analysis_id,frame_time,class_name,confidence,x1,y1,x2,y2,track_id) VALUES(?,?,?,?,?,?,?,?,?)',[(analysis_id,d['frame_time'],d['class_name'],d['confidence'],*d['bbox'],d['track_id']) for d in result['detections']])
  c.executemany('INSERT INTO tracks(analysis_id,track_id,class_name,first_seen,last_seen,points_json) VALUES(?,?,?,?,?,?)',[(analysis_id,t['track_id'],t['class_name'],t['first_seen'],t['last_seen'],json.dumps(t['points'])) for t in result['tracks']])
  for e in result['events']:
   c.execute('INSERT INTO events(id,analysis_id,timestamp,class_a,class_b,track_a,track_b,proximity_px,confidence,evidence_json) VALUES(?,?,?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),analysis_id,e['timestamp'],e['class_a'],e['class_b'],e['track_a'],e['track_b'],e['proximity_px'],e['confidence'],json.dumps(e['evidence'])))
  recs=make_recommendations(result['events'],counts)
  for r in recs:
   c.execute('INSERT INTO recommendations(id,analysis_id,concern,evidence,intervention,priority,estimated_cost,constraints_text,standards_status) VALUES(?,?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),analysis_id,r['concern'],r['evidence'],r['intervention'],r['priority'],r['estimated_cost'],r['constraints'],r['standards_status']))
 return summary

def make_recommendations(events,counts):
 recs=[]
 if events:
  recs.append({'concern':f'{len(events)} potential proximity candidate(s) require review','evidence':'Candidate events are frame-level pixel proximity observations; not confirmed near-misses. Review timestamps and source footage.','intervention':'Conduct a site audit of crossing placement, visibility, road-user paths and speed management.','priority':'high' if len(events)>=5 else 'medium','estimated_cost':10000,'constraints':'Qualified traffic/civil engineer must inspect site; pixel proximity is not physical distance.','standards_status':'IRC references require edition and clause verification before design.'})
 if counts.get('pedestrian',0)>0:
  recs.append({'concern':'Pedestrian activity observed in analysed frames','evidence':f"{counts['pedestrian']} pedestrian detections; this is sampled-frame count, not unique persons or exposure rate.",'intervention':'Review pedestrian desire lines and crossing-marking condition.','priority':'medium','estimated_cost':25000,'constraints':'Confirm site geometry, accessibility, traffic volume and local authority requirements.','standards_status':'Potential reference: IRC:103-2022; exact clauses not asserted.'})
 return recs
