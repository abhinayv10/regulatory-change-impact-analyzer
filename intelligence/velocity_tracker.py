import sqlite3
from typing import List, Dict, Any
from intelligence.database import DB_PATH

def get_cluster_velocity(cluster_id: int) -> Dict[str, Any]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT c.release_date, a.severity_score 
            FROM circulars c
            LEFT JOIN analyses a ON c.id = a.circular_id
            WHERE c.topic_cluster_id = ?
            ORDER BY c.release_date ASC
        ''', (cluster_id,))
        
        rows = cursor.fetchall()
        
        history = []
        for r in rows:
            history.append({
                "date": r["release_date"],
                "severity": r["severity_score"] or 0.0
            })
            
        amendments_count = len(history)
        avg_severity = sum(h["severity"] for h in history) / amendments_count if amendments_count > 0 else 0.0
        
        return {
            "cluster_id": cluster_id,
            "total_amendments": amendments_count,
            "average_severity": avg_severity,
            "timeline": history
        }

def get_threshold_trend(cluster_id: int) -> List[Dict[str, Any]]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT c.release_date, nc.label, nc.new_value, nc.unit
            FROM circulars c
            JOIN analyses a ON c.id = a.circular_id
            JOIN numeric_changes nc ON a.id = nc.analysis_id
            WHERE c.topic_cluster_id = ? AND nc.significance = 1
            ORDER BY c.release_date ASC
        ''', (cluster_id,))
        
        rows = cursor.fetchall()
        return [dict(r) for r in rows]
