from fastapi.testclient import TestClient
from app.main import app
from app.db import init_db
init_db()
client=TestClient(app)
def test_health():
 r=client.get('/api/health'); assert r.status_code==200 and r.json()['status']=='ok'
def test_dataset_manifest():
 r=client.get('/api/datasets'); assert r.status_code==200 and len(r.json())>=5
def test_models_explains_optional_detector():
 r=client.get('/api/models'); assert r.status_code==200 and 'weights_present' in r.json()
def test_upload_rejects_bad_extension():
 r=client.post('/api/upload',files={'file':('x.txt',b'not video','text/plain')}); assert r.status_code==400

def test_upload_video_metadata(tmp_path):
 import cv2
 import numpy as np
 video=tmp_path/'sample.mp4'
 writer=cv2.VideoWriter(str(video),cv2.VideoWriter_fourcc(*'mp4v'),10,(160,120))
 for _ in range(12): writer.write(np.zeros((120,160,3),dtype=np.uint8))
 writer.release()
 with video.open('rb') as f:
  r=client.post('/api/upload',files={'file':('sample.mp4',f,'video/mp4')})
 assert r.status_code==200, r.text
 data=r.json(); assert data['width']==160 and data['height']==120 and data['duration']>0
 analysis=client.post('/api/analyze/'+data['video_id'])
 assert analysis.status_code==200
 result=client.get('/api/analysis/'+analysis.json()['analysis_id'])
 assert result.status_code==200 and result.json()['status'].startswith('completed')
 assert result.json()['summary']['detection_count']==0
 report=client.get('/api/report/'+analysis.json()['analysis_id'])
 assert report.status_code==200 and report.headers['content-type']=='application/pdf'


def test_live_camera_rejects_unsupported_source():
 r=client.post('/api/live/start',params={'source':'https://example.com/video'})
 assert r.status_code==400

def test_live_session_not_found():
 r=client.get('/api/live/not-a-session')
 assert r.status_code==404


def test_risk_intelligence_empty_is_real_data():
    r=client.get('/api/risk-intelligence')
    assert r.status_code==200
    data=r.json()
    assert 'zones' in data and isinstance(data['zones'],list)
    assert data['candidate_episodes'] >= 0

def test_officer_alert_threshold_validation():
    r=client.post('/api/officer-alerts/evaluate?min_episodes=1&min_analyses=1')
    assert r.status_code==400

def test_officer_alert_review_not_found():
    r=client.patch('/api/officer-alerts/not-real?status=acknowledged')
    assert r.status_code==404

def test_site_listing_has_default_site():
    r=client.get('/api/sites')
    assert r.status_code==200
    assert any(x['id']=='default-site' for x in r.json())

def test_event_episode_grouping_suppresses_repeated_frame_observations():
    from app.analysis import _build_episodes
    evidence={'bbox_a':[10,10,30,30],'bbox_b':[35,10,55,30]}
    events=[
      {'timestamp':1.0,'class_a':'pedestrian','class_b':'motorcycle','track_a':1,'track_b':2,'confidence':.8,'evidence':evidence},
      {'timestamp':2.0,'class_a':'pedestrian','class_b':'motorcycle','track_a':1,'track_b':2,'confidence':.9,'evidence':evidence},
      {'timestamp':3.0,'class_a':'pedestrian','class_b':'motorcycle','track_a':1,'track_b':2,'confidence':.7,'evidence':evidence},
    ]
    episodes=_build_episodes(events,100,100)
    assert len(episodes)==1
    assert episodes[0]['observation_count']==3


def test_persistent_zone_creates_and_reviews_officer_alert():
    import uuid
    from app.db import conn
    zone='grid10:4:5'
    ids=[]
    with conn() as c:
        c.execute("INSERT OR IGNORE INTO videos(id,filename,path,duration,fps,width,height,uploaded_at,site_id) VALUES(?,?,?,?,?,?,?,?,?)",
                  ('test-video','test.mp4','test.mp4',10,10,100,100,'2026-12-15T00:00:00Z','default-site'))
        for analysis_id in ('test-analysis-a','test-analysis-b'):
            c.execute("INSERT OR IGNORE INTO analyses(id,video_id,status,started_at) VALUES(?,?,?,?)",
                      (analysis_id,'test-video','completed','2026-12-15T00:00:00Z'))
            eid=str(uuid.uuid4()); ids.append(eid)
            c.execute("""INSERT INTO event_episodes(id,site_id,analysis_id,zone_key,zone_x,zone_y,class_a,class_b,
                first_seen,last_seen,observation_count,confidence,evidence_json)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (eid,'default-site',analysis_id,zone,.45,.55,'pedestrian','motorcycle',1,2,2,.8,'[]'))
        eid=str(uuid.uuid4()); ids.append(eid)
        c.execute("""INSERT INTO event_episodes(id,site_id,analysis_id,zone_key,zone_x,zone_y,class_a,class_b,
            first_seen,last_seen,observation_count,confidence,evidence_json)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (eid,'default-site','test-analysis-a',zone,.45,.55,'pedestrian','car',3,4,1,.7,'[]'))
    response=client.post('/api/officer-alerts/evaluate?min_episodes=3&min_analyses=2&min_confidence=0.3')
    assert response.status_code==200,response.text
    alerts=client.get('/api/officer-alerts').json()
    alert=next(a for a in alerts if a['zone_key']==zone)
    update=client.patch(f"/api/officer-alerts/{alert['id']}?status=acknowledged")
    assert update.status_code==200 and update.json()['status']=='acknowledged'
    with conn() as c:
        c.execute("DELETE FROM officer_alerts WHERE id=?",(alert['id'],))
        c.execute("DELETE FROM event_episodes WHERE id IN (%s)" % ','.join('?'*len(ids)),ids)
        c.execute("DELETE FROM analyses WHERE id IN ('test-analysis-a','test-analysis-b')")
        c.execute("DELETE FROM videos WHERE id='test-video'")


def test_budget_prioritization_explains_score_and_respects_budget():
    r=client.post('/api/prioritize',json={'budget':30000,'costs':{},'weights':{'benefit':0.35,'feasibility':0.25,'evidence':0.25,'simplicity':0.15}})
    assert r.status_code==200,r.text
    data=r.json()
    assert data['total_assumed_cost']<=30000
    assert 'priority_score' in data['selected'][0]
    assert 'weighted average' in data['formula']
