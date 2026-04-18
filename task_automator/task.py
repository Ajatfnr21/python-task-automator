"""
Task definition and management.
"""

import uuid
import json
from enum import Enum
from datetime import datetime, timedelta
from typing import Callable, Dict, Any, Optional, List
from dataclasses import dataclass, field, asdict


class TaskPriority(Enum):
    LOW = 1
    MEDIUM = 5
    HIGH = 10
    CRITICAL = 20


class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"
    CANCELLED = "cancelled"


@dataclass
class Task:
    """Represents an automation task."""
    
    name: str
    action: Callable = field(repr=False)
    priority: TaskPriority = TaskPriority.MEDIUM
    args: tuple = field(default_factory=tuple)
    kwargs: Dict[str, Any] = field(default_factory=dict)
    max_retries: int = 3
    retry_delay: int = 60
    timeout: Optional[int] = None
    schedule: Optional[str] = None  # Cron expression
    one_time: bool = False
    run_at: Optional[datetime] = None
    dependencies: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: TaskStatus = field(default=TaskStatus.PENDING)
    created_at: datetime = field(default_factory=datetime.now)
    last_run: Optional[datetime] = None
    next_run: Optional[datetime] = None
    run_count: int = 0
    error_count: int = 0
    last_error: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert task to dictionary (excluding callable)."""
        data = asdict(self)
        data['priority'] = self.priority.value
        data['status'] = self.status.value
        data.pop('action', None)
        data['created_at'] = self.created_at.isoformat() if self.created_at else None
        data['last_run'] = self.last_run.isoformat() if self.last_run else None
        data['next_run'] = self.next_run.isoformat() if self.next_run else None
        return data
    
    def to_json(self) -> str:
        """Serialize task to JSON."""
        return json.dumps(self.to_dict(), indent=2)
    
    def is_due(self) -> bool:
        """Check if task is due to run."""
        if self.status in [TaskStatus.RUNNING, TaskStatus.CANCELLED]:
            return False
        if self.run_at:
            return datetime.now() >= self.run_at
        return True
    
    def can_retry(self) -> bool:
        """Check if task can be retried."""
        return self.error_count < self.max_retries
    
    def __hash__(self):
        return hash(self.id)
    
    def __eq__(self, other):
        if isinstance(other, Task):
            return self.id == other.id
        return False
