"""
Task Automator - A lightweight Python framework for task automation with scheduling.
"""

from .scheduler import TaskScheduler
from .task import Task, TaskPriority
from .executor import TaskExecutor
from .monitor import TaskMonitor

__version__ = "1.0.0"
__all__ = ["TaskScheduler", "Task", "TaskPriority", "TaskExecutor", "TaskMonitor"]
