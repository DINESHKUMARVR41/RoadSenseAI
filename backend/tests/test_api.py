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
