"""
Task monitoring and metrics collection.
"""

import time
import json
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from pathlib import Path
import threading

from .task import Task, TaskStatus


@dataclass
class TaskMetrics:
    """Metrics for task execution."""
    task_id: str
    task_name: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_ms: float = 0.0
    success: bool = False
    error_message: Optional[str] = None
    retry_count: int = 0


class TaskMonitor:
    """Monitor task execution and collect metrics."""
    
    def __init__(self, db_path: str = "task_metrics.db"):
        self.db_path = Path(db_path)
        self._lock = threading.RLock()
        self._ensure_db()
    
    def _ensure_db(self):
        """Ensure database and tables exist."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS task_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    task_name TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT,
                    duration_ms REAL,
                    status TEXT NOT NULL,
                    error_message TEXT,
                    retry_count INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS daily_stats (
                    date TEXT PRIMARY KEY,
                    total_tasks INTEGER DEFAULT 0,
                    successful INTEGER DEFAULT 0,
                    failed INTEGER DEFAULT 0,
                    avg_duration_ms REAL DEFAULT 0.0
                )
            """)
    
    def record_start(self, task: Task) -> int:
        """Record task start. Returns run ID."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """INSERT INTO task_runs 
                   (task_id, task_name, start_time, status) 
                   VALUES (?, ?, ?, ?)""",
                (task.id, task.name, datetime.now().isoformat(), task.status.value)
            )
            return cursor.lastrowid
    
    def record_end(self, run_id: int, task: Task, success: bool, error: Optional[str] = None):
        """Record task completion."""
        end_time = datetime.now()
        
        with sqlite3.connect(self.db_path) as conn:
            # Get start time
            cursor = conn.execute(
                "SELECT start_time FROM task_runs WHERE id = ?",
                (run_id,)
            )
            row = cursor.fetchone()
            
            if row:
                start_time = datetime.fromisoformat(row[0])
                duration_ms = (end_time - start_time).total_seconds() * 1000
                
                conn.execute(
                    """UPDATE task_runs 
                       SET end_time = ?, duration_ms = ?, status = ?, 
                           error_message = ?, retry_count = ?
                       WHERE id = ?""",
                    (end_time.isoformat(), duration_ms, 
                     task.status.value, error, task.error_count, run_id)
                )
                
                # Update daily stats
                date_str = end_time.strftime("%Y-%m-%d")
                status_col = 'successful' if success else 'failed'
                
                conn.execute(f"""
                    INSERT INTO daily_stats (date, total_tasks, {status_col})
                    VALUES (?, 1, 1)
                    ON CONFLICT(date) DO UPDATE SET
                        total_tasks = total_tasks + 1,
                        {status_col} = {status_col} + 1,
                        avg_duration_ms = (
                            SELECT AVG(duration_ms) FROM task_runs 
                            WHERE DATE(start_time) = ?
                        )
                """, (date_str, date_str))
    
    def get_stats(self, days: int = 7) -> Dict[str, Any]:
        """Get statistics for the last N days."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            
            since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
            
            cursor = conn.execute(
                """SELECT * FROM daily_stats WHERE date >= ? ORDER BY date DESC""",
                (since,)
            )
            daily = [dict(row) for row in cursor.fetchall()]
            
            cursor = conn.execute(
                """SELECT 
                    COUNT(*) as total_runs,
                    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as successful,
                    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed,
                    AVG(duration_ms) as avg_duration,
                    MAX(duration_ms) as max_duration,
                    MIN(duration_ms) as min_duration
                   FROM task_runs WHERE DATE(start_time) >= ?""",
                (since,)
            )
            summary = dict(cursor.fetchone())
            
            return {
                'period_days': days,
                'daily_breakdown': daily,
                'summary': summary
            }
    
    def get_task_history(self, task_id: str, limit: int = 100) -> List[Dict]:
        """Get execution history for a specific task."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """SELECT * FROM task_runs 
                   WHERE task_id = ? 
                   ORDER BY start_time DESC LIMIT ?""",
                (task_id, limit)
            )
            return [dict(row) for row in cursor.fetchall()]
    
    def export_json(self, output_path: str, days: int = 30):
        """Export metrics to JSON file."""
        data = self.get_stats(days)
        
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
            cursor = conn.execute(
                "SELECT * FROM task_runs WHERE DATE(start_time) >= ?",
                (since,)
            )
            data['runs'] = [dict(row) for row in cursor.fetchall()]
        
        Path(output_path).write_text(json.dumps(data, indent=2, default=str))
        return output_path


class HealthCheck:
    """System health monitoring."""
    
    @staticmethod
    def check_scheduler_health(scheduler) -> Dict[str, Any]:
        """Check scheduler health status."""
        tasks = scheduler.get_tasks()
        
        pending = len([t for t in tasks if t.status == TaskStatus.PENDING])
        running = len([t for t in tasks if t.status == TaskStatus.RUNNING])
        failed = len([t for t in tasks if t.status == TaskStatus.FAILED])
        
        # Check for stale tasks (running too long)
        stale_threshold = timedelta(hours=1)
        stale_tasks = [
            t for t in tasks 
            if t.status == TaskStatus.RUNNING and t.last_run 
            and (datetime.now() - t.last_run) > stale_threshold
        ]
        
        health_status = "healthy"
        if failed > len(tasks) * 0.1:  # More than 10% failed
            health_status = "degraded"
        if stale_tasks:
            health_status = "critical"
        
        return {
            'status': health_status,
            'total_tasks': len(tasks),
            'pending': pending,
            'running': running,
            'failed': failed,
            'stale_tasks': len(stale_tasks),
            'timestamp': datetime.now().isoformat()
        }
