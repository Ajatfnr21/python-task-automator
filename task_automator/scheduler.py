"""
Task scheduler with priority queue and cron-like scheduling.
"""

import heapq
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable, Any
from croniter import croniter
import logging

from .task import Task, TaskStatus, TaskPriority

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TaskScheduler:
    """Priority-based task scheduler with cron support."""
    
    def __init__(self, max_concurrent: int = 5):
        self.tasks: Dict[str, Task] = {}
        self._queue: List[tuple] = []  # (priority_neg, created_at, task_id)
        self._lock = threading.RLock()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self.max_concurrent = max_concurrent
        self._active_tasks: Dict[str, threading.Thread] = {}
        self._callbacks: Dict[str, List[Callable]] = {
            'on_complete': [],
            'on_error': [],
            'on_start': []
        }
    
    def add_task(self, task: Task) -> str:
        """Add a task to the scheduler."""
        with self._lock:
            self.tasks[task.id] = task
            priority_val = -task.priority.value  # Negative for max-heap
            heapq.heappush(self._queue, (priority_val, task.created_at, task.id))
            
            # Calculate next run for scheduled tasks
            if task.schedule:
                task.next_run = self._get_next_run_time(task.schedule)
            
            logger.info(f"Task '{task.name}' (ID: {task.id}) added with priority {task.priority.name}")
            return task.id
    
    def schedule(self, name: str, action: Callable, priority: TaskPriority = TaskPriority.MEDIUM,
                 schedule: Optional[str] = None, one_time: bool = False, 
                 run_at: Optional[datetime] = None, **kwargs) -> str:
        """Create and schedule a new task."""
        task = Task(
            name=name,
            action=action,
            priority=priority,
            schedule=schedule,
            one_time=one_time,
            run_at=run_at,
            **kwargs
        )
        return self.add_task(task)
    
    def remove_task(self, task_id: str) -> bool:
        """Remove a task from the scheduler."""
        with self._lock:
            if task_id in self.tasks:
                task = self.tasks[task_id]
                task.status = TaskStatus.CANCELLED
                del self.tasks[task_id]
                logger.info(f"Task {task_id} removed")
                return True
            return False
    
    def start(self):
        """Start the scheduler."""
        if self._running:
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self._thread.start()
        logger.info("Task scheduler started")
    
    def stop(self):
        """Stop the scheduler."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("Task scheduler stopped")
    
    def _scheduler_loop(self):
        """Main scheduler loop."""
        while self._running:
            try:
                self._process_queue()
                time.sleep(1)
            except Exception as e:
                logger.error(f"Scheduler error: {e}")
    
    def _process_queue(self):
        """Process the task queue."""
        with self._lock:
            # Clean up completed threads
            done = [tid for tid, t in self._active_tasks.items() if not t.is_alive()]
            for tid in done:
                del self._active_tasks[tid]
            
            # Check for available slots
            available_slots = self.max_concurrent - len(self._active_tasks)
            if available_slots <= 0:
                return
            
            # Find due tasks
            due_tasks = []
            new_queue = []
            
            while self._queue and len(due_tasks) < available_slots:
                priority_val, created_at, task_id = heapq.heappop(self._queue)
                task = self.tasks.get(task_id)
                
                if task and task.status == TaskStatus.PENDING and task.is_due():
                    # Check dependencies
                    if self._dependencies_met(task):
                        due_tasks.append(task)
                    else:
                        new_queue.append((priority_val, created_at, task_id))
                elif task and task.status == TaskStatus.PENDING and task.schedule:
                    # Reschedule future tasks
                    if task.next_run and datetime.now() < task.next_run:
                        new_queue.append((priority_val, created_at, task_id))
                    else:
                        due_tasks.append(task)
                elif task:
                    new_queue.append((priority_val, created_at, task_id))
            
            # Restore remaining items to queue
            for item in new_queue:
                heapq.heappush(self._queue, item)
            
            # Execute due tasks
            for task in due_tasks:
                self._execute_task(task)
    
    def _dependencies_met(self, task: Task) -> bool:
        """Check if all task dependencies are completed."""
        for dep_id in task.dependencies:
            dep = self.tasks.get(dep_id)
            if not dep or dep.status != TaskStatus.COMPLETED:
                return False
        return True
    
    def _execute_task(self, task: Task):
        """Execute a task in a separate thread."""
        def run_task():
            from .executor import TaskExecutor
            executor = TaskExecutor()
            executor.execute(task)
            
            # Reschedule if recurring
            if task.schedule and not task.one_time and task.status == TaskStatus.COMPLETED:
                task.status = TaskStatus.PENDING
                task.next_run = self._get_next_run_time(task.schedule)
                with self._lock:
                    priority_val = -task.priority.value
                    heapq.heappush(self._queue, (priority_val, task.created_at, task.id))
        
        thread = threading.Thread(target=run_task, daemon=True)
        self._active_tasks[task.id] = thread
        thread.start()
    
    def _get_next_run_time(self, cron_expr: str) -> datetime:
        """Calculate next run time from cron expression."""
        try:
            itr = croniter(cron_expr, datetime.now())
            return itr.get_next(datetime)
        except Exception:
            return datetime.now() + timedelta(hours=1)
    
    def get_tasks(self, status: Optional[TaskStatus] = None) -> List[Task]:
        """Get all tasks, optionally filtered by status."""
        with self._lock:
            tasks = list(self.tasks.values())
            if status:
                tasks = [t for t in tasks if t.status == status]
            return sorted(tasks, key=lambda t: (-t.priority.value, t.created_at))
    
    def get_task(self, task_id: str) -> Optional[Task]:
        """Get a specific task by ID."""
        return self.tasks.get(task_id)
    
    def on(self, event: str, callback: Callable):
        """Register an event callback."""
        if event in self._callbacks:
            self._callbacks[event].append(callback)
    
    def trigger(self, event: str, task: Task):
        """Trigger event callbacks."""
        for callback in self._callbacks.get(event, []):
            try:
                callback(task)
            except Exception as e:
                logger.error(f"Callback error: {e}")
