import sqlite3
from contextlib import contextmanager
from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos(id TEXT PRIMARY KEY, filename TEXT, path TEXT, duration REAL, fps REAL, width INTEGER, height INTEGER, uploaded_at TEXT, site_id TEXT);
CREATE TABLE IF NOT EXISTS analyses(id TEXT PRIMARY KEY, video_id TEXT, status TEXT, detector TEXT, started_at TEXT, completed_at TEXT, summary_json TEXT, FOREIGN KEY(video_id) REFERENCES videos(id));
CREATE TABLE IF NOT EXISTS detections(id INTEGER PRIMARY KEY AUTOINCREMENT, analysis_id TEXT, frame_time REAL, class_name TEXT, confidence REAL, x1 REAL, y1 REAL, x2 REAL, y2 REAL, track_id INTEGER);
CREATE TABLE IF NOT EXISTS tracks(id INTEGER PRIMARY KEY AUTOINCREMENT, analysis_id TEXT, track_id INTEGER, class_name TEXT, first_seen REAL, last_seen REAL, points_json TEXT);
CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, analysis_id TEXT, timestamp REAL, class_a TEXT, class_b TEXT, track_a INTEGER, track_b INTEGER, proximity_px REAL, confidence REAL, evidence_json TEXT, review_status TEXT DEFAULT 'needs_review');
CREATE TABLE IF NOT EXISTS calibrations(id INTEGER PRIMARY KEY AUTOINCREMENT, video_id TEXT, image_points_json TEXT, world_points_json TEXT, homography_json TEXT, reprojection_error REAL, created_at TEXT);
CREATE TABLE IF NOT EXISTS recommendations(id TEXT PRIMARY KEY, analysis_id TEXT, concern TEXT, evidence TEXT, intervention TEXT, priority TEXT, estimated_cost REAL, constraints_text TEXT, standards_status TEXT, approval_status TEXT DEFAULT 'pending');
CREATE TABLE IF NOT EXISTS interventions(id TEXT PRIMARY KEY, name TEXT, category TEXT, assumed_cost REAL, description TEXT, expected_benefit REAL DEFAULT 3, feasibility REAL DEFAULT 3, evidence_strength REAL DEFAULT 2, complexity REAL DEFAULT 3);
CREATE TABLE IF NOT EXISTS comparisons(id TEXT PRIMARY KEY, baseline_id TEXT, followup_id TEXT, result_json TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY, analysis_id TEXT, path TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS datasets(id TEXT PRIMARY KEY, name TEXT, source TEXT, licence TEXT, status TEXT, notes TEXT);
CREATE TABLE IF NOT EXISTS sites(id TEXT PRIMARY KEY, name TEXT NOT NULL, location_label TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS event_episodes(id TEXT PRIMARY KEY, site_id TEXT, analysis_id TEXT, zone_key TEXT, zone_x REAL, zone_y REAL, class_a TEXT, class_b TEXT, first_seen REAL, last_seen REAL, observation_count INTEGER, confidence REAL, evidence_json TEXT, review_status TEXT DEFAULT 'needs_review');
CREATE TABLE IF NOT EXISTS officer_alerts(id TEXT PRIMARY KEY, site_id TEXT, zone_key TEXT, status TEXT DEFAULT 'new', reason TEXT, episode_count INTEGER, analysis_count INTEGER, confidence REAL, created_at TEXT, updated_at TEXT, reviewer TEXT, resolution_note TEXT);
"""
@contextmanager
def conn():
    c=sqlite3.connect(DB_PATH)
    c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        yield c
        c.commit()
    finally:
        c.close()

def init_db():
    with conn() as c:
        c.executescript(SCHEMA)
        # Upgrade databases created by earlier releases without dropping user data.
        cols={r["name"] for r in c.execute("PRAGMA table_info(videos)")}
        if "site_id" not in cols:
            c.execute("ALTER TABLE videos ADD COLUMN site_id TEXT")
        c.execute("INSERT OR IGNORE INTO sites(id,name,location_label,created_at) VALUES('default-site','Default monitoring site','Not specified',CURRENT_TIMESTAMP)")
        c.execute("UPDATE videos SET site_id='default-site' WHERE site_id IS NULL")
        intcols={r["name"] for r in c.execute("PRAGMA table_info(interventions)")}
        for col in ("expected_benefit","feasibility","evidence_strength","complexity"):
            if col not in intcols:
                c.execute(f"ALTER TABLE interventions ADD COLUMN {col} REAL DEFAULT 3")
        defaults=[
          ('crossing_markings','Restore pedestrian crossing markings','markings',25000,'Illustrative planning placeholder; obtain local estimate',4,4,3,2),
          ('visibility_audit','Visibility obstruction audit','audit',10000,'Illustrative planning placeholder; obtain local estimate',3,5,4,1),
          ('signage','Improve sign and marking conspicuity','signage',18000,'Illustrative planning placeholder; obtain local estimate',3,4,3,2),
          ('speed_review','Review speed-management measures','speed',50000,'Requires traffic engineering assessment',4,3,3,4),
          ('refuge_island','Assess refuge island feasibility','civil',250000,'Feasibility and design required',4,2,2,5)]
        c.executemany('''INSERT OR IGNORE INTO interventions(id,name,category,assumed_cost,description,expected_benefit,feasibility,evidence_strength,complexity)
            VALUES(?,?,?,?,?,?,?,?,?)''',defaults)
        for iid,benefit,feasibility,evidence,complexity in (
            ('crossing_markings',4,4,3,2),('visibility_audit',3,5,4,1),('signage',3,4,3,2),
            ('speed_review',4,3,3,4),('refuge_island',4,2,2,5)):
            c.execute('''UPDATE interventions SET expected_benefit=?,feasibility=?,evidence_strength=?,complexity=?
                WHERE id=? AND expected_benefit=3 AND feasibility=3 AND evidence_strength=3 AND complexity=3''',
                (benefit,feasibility,evidence,complexity,iid))
