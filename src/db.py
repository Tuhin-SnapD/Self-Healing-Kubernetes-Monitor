"""
Database module for storing self-healing actions and cluster health history.
Uses SQLite for simplicity and portability.
"""
import sqlite3
import json
from datetime import datetime
from typing import List, Dict, Optional
import os

DEFAULT_DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'data',
    'healing_history.db',
)
DB_PATH = os.getenv('DB_PATH', DEFAULT_DB_PATH)


class HealingDB:
    """Database handler for self-healing actions."""
    
    def __init__(self, db_path: str = DB_PATH):
        """Initialize database connection and create tables if needed."""
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path) if os.path.dirname(db_path) else '.', exist_ok=True)
        self._init_db()
    
    def _init_db(self):
        """Create database tables if they don't exist."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS healing_actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                alert_name TEXT NOT NULL,
                namespace TEXT,
                pod_name TEXT,
                deployment_name TEXT,
                issue_type TEXT NOT NULL,
                action_taken TEXT NOT NULL,
                status TEXT NOT NULL,
                details TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS cluster_health (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                namespace TEXT,
                pod_name TEXT,
                cpu_usage REAL,
                memory_usage REAL,
                restart_count INTEGER,
                status TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def log_healing_action(self, alert_name: str, namespace: str, pod_name: str,
                          deployment_name: str, issue_type: str, action_taken: str,
                          status: str, details: Optional[Dict] = None):
        """Log a self-healing action."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO healing_actions 
            (timestamp, alert_name, namespace, pod_name, deployment_name, 
             issue_type, action_taken, status, details)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            datetime.utcnow().isoformat(),
            alert_name,
            namespace,
            pod_name,
            deployment_name,
            issue_type,
            action_taken,
            status,
            json.dumps(details) if details else None
        ))
        
        conn.commit()
        conn.close()
    
    def get_healing_history(self, limit: int = 100) -> List[Dict]:
        """Get recent healing actions."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM healing_actions
            ORDER BY timestamp DESC
            LIMIT ?
        ''', (limit,))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def get_statistics(self) -> Dict:
        """Get statistics about healing actions."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT COUNT(*) FROM healing_actions')
        total_actions = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM healing_actions WHERE status = "success"')
        successful_actions = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM healing_actions WHERE status = "failed"')
        failed_actions = cursor.fetchone()[0]
        
        cursor.execute('''
            SELECT issue_type, COUNT(*) as count
            FROM healing_actions
            GROUP BY issue_type
        ''')
        issue_breakdown = {row[0]: row[1] for row in cursor.fetchall()}
        
        conn.close()
        
        return {
            'total_actions': total_actions,
            'successful_actions': successful_actions,
            'failed_actions': failed_actions,
            'success_rate': (successful_actions / total_actions * 100) if total_actions > 0 else 0,
            'issue_breakdown': issue_breakdown
        }
    
    def log_cluster_health(self, namespace: str, pod_name: str, cpu_usage: float,
                          memory_usage: float, restart_count: int, status: str):
        """Log cluster health metrics."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO cluster_health
            (timestamp, namespace, pod_name, cpu_usage, memory_usage, restart_count, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            datetime.utcnow().isoformat(),
            namespace,
            pod_name,
            cpu_usage,
            memory_usage,
            restart_count,
            status
        ))
        
        conn.commit()
        conn.close()

