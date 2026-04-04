import sqlite3
import json
import os
from typing import List, Dict, Any

DB_PATH = os.path.join("data", "regulatory.db")

def init_db():
    os.makedirs("data", exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS circulars (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT,
                circular_number TEXT UNIQUE,
                title TEXT,
                release_date TEXT,
                pdf_url TEXT,
                local_path TEXT,
                tfidf_vector TEXT,
                topic_cluster_id INTEGER,
                ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                full_text TEXT
            )
        ''')
        
        conn.execute('''
            CREATE TABLE IF NOT EXISTS analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                circular_id INTEGER,
                compared_to_circular_id INTEGER,
                analysis_json TEXT,
                impact_brief_json TEXT,
                severity_score REAL,
                analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(circular_id) REFERENCES circulars(id)
            )
        ''')
        
        conn.execute('''
            CREATE TABLE IF NOT EXISTS numeric_changes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                analysis_id INTEGER,
                clause_id TEXT,
                label TEXT,
                old_value TEXT,
                new_value TEXT,
                unit TEXT,
                delta_pct REAL,
                direction TEXT,
                signal_type TEXT,
                significance BOOLEAN,
                FOREIGN KEY(analysis_id) REFERENCES analyses(id)
            )
        ''')
        conn.commit()

def save_circular(source: str, circular_number: str, title: str, release_date: str, full_text: str) -> int:
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR IGNORE INTO circulars (source, circular_number, title, release_date, full_text)
            VALUES (?, ?, ?, ?, ?)
        ''', (source, circular_number, title, release_date, full_text))
        conn.commit()
        
        cursor.execute("SELECT id FROM circulars WHERE circular_number = ?", (circular_number,))
        res = cursor.fetchone()
        return res[0] if res else -1

def update_cluster_id(circular_id: int, cluster_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("UPDATE circulars SET topic_cluster_id = ? WHERE id = ?", (cluster_id, circular_id))
        conn.commit()

def get_all_circulars() -> List[Dict[str, Any]]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM circulars ORDER BY id DESC")
        return [dict(row) for row in cursor.fetchall()]

def get_most_recent_in_cluster(cluster_id: int, exclude_id: int) -> Dict[str, Any]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM circulars 
            WHERE topic_cluster_id = ? AND id != ? 
            ORDER BY ingested_at DESC LIMIT 1
        ''', (cluster_id, exclude_id))
        res = cursor.fetchone()
        return dict(res) if res else {}
