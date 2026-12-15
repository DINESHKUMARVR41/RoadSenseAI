import uuid, json
from datetime import datetime, timezone
from collections import Counter
from .db import conn
from .config import MODEL_PATH, SAMPLE_EVERY_SECONDS
from .vision import process_video

def now():
    return datetime.now(timezone.utc).isoformat()

def _build_episodes(events, width, height):
    """Collapse repeated sampled-frame observations into temporal episodes."""
    groups={}
    for e in events:
        ba=e.get("evidence",{}).get("bbox_a",[0,0,0,0])
        bb=e.get("evidence",{}).get("bbox_b",[0,0,0,0])
        x=((ba[0]+ba[2]+bb[0]+bb[2])/4)/max(width,1)
        y=((ba[1]+ba[3]+bb[1]+bb[3])/4)/max(height,1)
        zone_x=max(0,min(9,int(x*10))); zone_y=max(0,min(9,int(y*10)))
        pair=tuple(sorted((f"{e['class_a']}:{e['track_a']}",f"{e['class_b']}:{e['track_b']}")))
        key=(pair,zone_x,zone_y)
        groups.setdefault(key,[]).append(e)
    episodes=[]
    for (pair,zx,zy),items in groups.items():
        items.sort(key=lambda x:x["timestamp"])
        clusters=[]
        for e in items:
            if not clusters or e["timestamp"]-clusters[-1][-1]["timestamp"]>5.0:
                clusters.append([e])
            else:
                clusters[-1].append(e)
        for cluster in clusters:
            first,last=cluster[0],cluster[-1]
            # A single frame is retained as a candidate episode, not a confirmed conflict.
            episodes.append({
                "zone_key":f"grid10:{zx}:{zy}","zone_x":(zx+.5)/10,"zone_y":(zy+.5)/10,
                "class_a":first["class_a"],"class_b":first["class_b"],
                "first_seen":first["timestamp"],"last_seen":last["timestamp"],
                "observation_count":len(cluster),
                "confidence":sum(x["confidence"] for x in cluster)/len(cluster),
                "evidence":cluster[:20]
            })
    return episodes

def run_analysis(analysis_id, video_id, path):
    result=process_video(path,MODEL_PATH,SAMPLE_EVERY_SECONDS)
    counts=Counter(d['class_name'] for d in result['detections'])
    summary={'detector':result['detector'],'detector_error':result['error'],'processed_frames':result['processed_frames'],
      'detection_count':len(result['detections']),'class_counts':dict(counts),'track_count':len(result['tracks']),
      'candidate_event_count':len(result['events']),'candidate_episode_count':0,'duration_seconds':0,
      'mode':'real_cv' if result['detector']!='unavailable' else 'detector_unavailable'}
    with conn() as c:
        video=c.execute('SELECT width,height,site_id FROM videos WHERE id=?',(video_id,)).fetchone()
        site_id=video['site_id'] or 'default-site'
        episodes=_build_episodes(result['events'],video['width'],video['height'])
        summary['candidate_episode_count']=len(episodes)
        c.execute('UPDATE analyses SET status=?,detector=?,completed_at=?,summary_json=? WHERE id=?',
          ('completed' if result['error'] is None else 'completed_with_warning',result['detector'],now(),json.dumps(summary),analysis_id))
        c.executemany('INSERT INTO detections(analysis_id,frame_time,class_name,confidence,x1,y1,x2,y2,track_id) VALUES(?,?,?,?,?,?,?,?,?)',
          [(analysis_id,d['frame_time'],d['class_name'],d['confidence'],*d['bbox'],d['track_id']) for d in result['detections']])
        c.executemany('INSERT INTO tracks(analysis_id,track_id,class_name,first_seen,last_seen,points_json) VALUES(?,?,?,?,?,?)',
          [(analysis_id,t['track_id'],t['class_name'],t['first_seen'],t['last_seen'],json.dumps(t['points'])) for t in result['tracks']])
        for e in result['events']:
            c.execute('INSERT INTO events(id,analysis_id,timestamp,class_a,class_b,track_a,track_b,proximity_px,confidence,evidence_json) VALUES(?,?,?,?,?,?,?,?,?,?)',
              (str(uuid.uuid4()),analysis_id,e['timestamp'],e['class_a'],e['class_b'],e['track_a'],e['track_b'],e['proximity_px'],e['confidence'],json.dumps(e['evidence'])))
        for ep in episodes:
            c.execute('INSERT INTO event_episodes(id,site_id,analysis_id,zone_key,zone_x,zone_y,class_a,class_b,first_seen,last_seen,observation_count,confidence,evidence_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
              (str(uuid.uuid4()),site_id,analysis_id,ep['zone_key'],ep['zone_x'],ep['zone_y'],ep['class_a'],ep['class_b'],ep['first_seen'],ep['last_seen'],ep['observation_count'],ep['confidence'],json.dumps(ep['evidence'])))
        recs=make_recommendations(result['events'],counts)
        for r in recs:
            c.execute('INSERT INTO recommendations(id,analysis_id,concern,evidence,intervention,priority,estimated_cost,constraints_text,standards_status) VALUES(?,?,?,?,?,?,?,?,?)',
              (str(uuid.uuid4()),analysis_id,r['concern'],r['evidence'],r['intervention'],r['priority'],r['estimated_cost'],r['constraints'],r['standards_status']))
    return summary

def make_recommendations(events,counts):
    recs=[]
    if events:
        recs.append({'concern':f'{len(events)} potential proximity observation(s) require review',
          'evidence':'Same-frame pixel proximity observations grouped for review; not confirmed near-misses and not a physical-distance measurement.',
          'intervention':'Conduct a site audit of crossing placement, visibility, road-user paths and speed management.',
          'priority':'high' if len(events)>=5 else 'medium','estimated_cost':10000,
          'constraints':'Qualified traffic/civil engineer must inspect site; pixel proximity is not physical distance.',
          'standards_status':'No standards clause asserted; verify current applicable authority requirements.'})
    if counts.get('pedestrian',0)>0:
        recs.append({'concern':'Pedestrian activity observed in analysed frames',
          'evidence':f"{counts['pedestrian']} pedestrian detections; sampled-frame count, not unique persons or exposure rate.",
          'intervention':'Review pedestrian desire lines and crossing-marking condition.',
          'priority':'medium','estimated_cost':25000,
          'constraints':'Confirm site geometry, accessibility, traffic volume and local authority requirements.',
          'standards_status':'No standards clause asserted; verify current applicable authority requirements.'})
    return recs
