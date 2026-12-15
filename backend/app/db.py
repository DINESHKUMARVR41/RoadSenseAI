import sqlite3
from contextlib import contextmanager
from .config import DB_PATH
SCHEMA = """
CREATE TABLE IF NOT EXISTS videos(id TEXT PRIMARY KEY, filename TEXT, path TEXT, duration REAL, fps REAL, width INTEGER, height INTEGER, uploaded_at TEXT);
CREATE TABLE IF NOT EXISTS analyses(id TEXT PRIMARY KEY, video_id TEXT, status TEXT, detector TEXT, started_at TEXT, completed_at TEXT, summary_json TEXT, FOREIGN KEY(video_id) REFERENCES videos(id));
CREATE TABLE IF NOT EXISTS detections(id INTEGER PRIMARY KEY AUTOINCREMENT, analysis_id TEXT, frame_time REAL, class_name TEXT, confidence REAL, x1 REAL, y1 REAL, x2 REAL, y2 REAL, track_id INTEGER);
CREATE TABLE IF NOT EXISTS tracks(id INTEGER PRIMARY KEY AUTOINCREMENT, analysis_id TEXT, track_id INTEGER, class_name TEXT, first_seen REAL, last_seen REAL, points_json TEXT);
CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, analysis_id TEXT, timestamp REAL, class_a TEXT, class_b TEXT, track_a INTEGER, track_b INTEGER, proximity_px REAL, confidence REAL, evidence_json TEXT, review_status TEXT DEFAULT 'needs_review');
CREATE TABLE IF NOT EXISTS calibrations(id INTEGER PRIMARY KEY AUTOINCREMENT, video_id TEXT, image_points_json TEXT, world_points_json TEXT, homography_json TEXT, reprojection_error REAL, created_at TEXT);
CREATE TABLE IF NOT EXISTS recommendations(id TEXT PRIMARY KEY, analysis_id TEXT, concern TEXT, evidence TEXT, intervention TEXT, priority TEXT, estimated_cost REAL, constraints_text TEXT, standards_status TEXT, approval_status TEXT DEFAULT 'pending');
CREATE TABLE IF NOT EXISTS interventions(id TEXT PRIMARY KEY, name TEXT, category TEXT, assumed_cost REAL, description TEXT);
CREATE TABLE IF NOT EXISTS comparisons(id TEXT PRIMARY KEY, baseline_id TEXT, followup_id TEXT, result_json TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY, analysis_id TEXT, path TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS datasets(id TEXT PRIMARY KEY, name TEXT, source TEXT, licence TEXT, status TEXT, notes TEXT);
"""
@contextmanager
def conn():
 c=sqlite3.connect(DB_PATH); c.row_factory=sqlite3.Row
 try: yield c; c.commit()
 finally: c.close()
def init_db():
 with conn() as c:
  c.executescript(SCHEMA)
  defaults=[('crossing_markings','Restore pedestrian crossing markings','markings',25000,'Planning placeholder; obtain local estimate'),('visibility_audit','Visibility obstruction audit','audit',10000,'Planning placeholder; obtain local estimate'),('signage','Improve sign and marking conspicuity','signage',18000,'Planning placeholder; obtain local estimate'),('speed_review','Review speed-management measures','speed',50000,'Requires traffic engineering assessment'),('refuge_island','Assess refuge island feasibility','civil',250000,'Feasibility and design required')]
  c.executemany('INSERT OR IGNORE INTO interventions(id,name,category,assumed_cost,description) VALUES(?,?,?,?,?)',defaults)
