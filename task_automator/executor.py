"""
Task execution engine with retry logic and monitoring.
"""

import time
import signal
import logging
from typing import Any
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from functools import wraps

from .task import Task, TaskStatus

logger = logging.getLogger(__name__)


class TaskTimeout(Exception):
    """Raised when a task exceeds its timeout."""
    pass


class TaskExecutor:
    """Executes tasks with error handling and retry logic."""
    
    def __init__(self):
        self._current_task: Task = None
        self._interrupted = False
    
    def execute(self, task: Task) -> Any:
        """Execute a single task with retry logic."""
        self._current_task = task
        task.status = TaskStatus.RUNNING
        task.last_run = __import__('datetime').datetime.now()
        task.run_count += 1
        
        logger.info(f"Executing task '{task.name}' (ID: {task.id})")
        
        result = None
        success = False
        
        while task.error_count <= task.max_retries and not success:
            try:
                if task.timeout:
                    result = self._execute_with_timeout(task)
                else:
                    result = task.action(*task.args, **task.kwargs)
                
                success = True
                task.status = TaskStatus.COMPLETED
                task.last_error = None
                logger.info(f"Task '{task.name}' completed successfully")
                
            except Exception as e:
                task.error_count += 1
                task.last_error = str(e)
                logger.error(f"Task '{task.name}' failed (attempt {task.error_count}/{task.max_retries}): {e}")
                
                if task.error_count <= task.max_retries:
                    task.status = TaskStatus.RETRYING
                    time.sleep(task.retry_delay)
                else:
                    task.status = TaskStatus.FAILED
                    logger.error(f"Task '{task.name}' failed permanently after {task.max_retries} retries")
        
        return result
    
    def _execute_with_timeout(self, task: Task) -> Any:
        """Execute task with timeout using thread pool."""
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(task.action, *task.args, **task.kwargs)
            try:
                return future.result(timeout=task.timeout)
            except FutureTimeoutError:
                raise TaskTimeout(f"Task exceeded timeout of {task.timeout}s")
    
    def interrupt(self):
        """Interrupt the currently running task."""
        if self._current_task and self._current_task.status == TaskStatus.RUNNING:
            self._interrupted = True
            logger.warning(f"Interrupting task '{self._current_task.name}'")


def retry_on_error(max_retries: int = 3, delay: float = 1.0, exceptions: tuple = (Exception,)):
    """Decorator for retrying function execution."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        logger.warning(f"Retry {attempt + 1}/{max_retries} for {func.__name__}: {e}")
                        time.sleep(delay)
                    else:
                        raise last_exception
            return None
        return wrapper
    return decorator


def timeout(seconds: float):
    """Decorator to add timeout to a function."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(func, *args, **kwargs)
                try:
                    return future.result(timeout=seconds)
                except FutureTimeoutError:
                    raise TaskTimeout(f"Function exceeded timeout of {seconds}s")
        return wrapper
    return decorator
