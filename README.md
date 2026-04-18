# Task Automator

A lightweight Python framework for task automation with scheduling, priority queues, and monitoring.

## Features

- **Priority-based scheduling** - Tasks are executed based on priority levels (LOW, MEDIUM, HIGH, CRITICAL)
- **Cron-like scheduling** - Schedule tasks using standard cron expressions
- **Dependency management** - Set task dependencies to ensure proper execution order
- **Retry logic** - Automatic retries with configurable delays
- **Timeout handling** - Set timeouts for task execution
- **Monitoring & metrics** - SQLite-based metrics collection with health checks
- **Concurrent execution** - Run multiple tasks in parallel

## Installation

```bash
pip install -e .
```

## Quick Start

```python
from task_automator import TaskScheduler, TaskPriority
import time

# Create scheduler
scheduler = TaskScheduler(max_concurrent=5)

# Define a task
def send_email(recipient, subject):
    print(f"Sending email to {recipient}: {subject}")
    time.sleep(2)
    return True

# Schedule tasks
scheduler.schedule(
    name="Daily Report",
    action=send_email,
    args=("admin@example.com", "Daily Report"),
    priority=TaskPriority.HIGH,
    schedule="0 9 * * *"  # Daily at 9 AM
)

scheduler.schedule(
    name="Weekly Backup",
    action=send_email,
    args=("backup@example.com", "Weekly Backup"),
    priority=TaskPriority.MEDIUM,
    schedule="0 0 * * 0"  # Weekly on Sunday
)

# Start scheduler
scheduler.start()

# Keep running
try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    scheduler.stop()
```

## Advanced Usage

### Task Dependencies

```python
from task_automator import TaskScheduler, Task, TaskPriority

scheduler = TaskScheduler()

# Create dependent tasks
task1_id = scheduler.schedule(name="Download Data", action=download_func, priority=TaskPriority.HIGH)
task2 = Task(
    name="Process Data",
    action=process_func,
    priority=TaskPriority.HIGH,
    dependencies=[task1_id]  # Won't run until task1 completes
)
scheduler.add_task(task2)
```

### Retry Logic

```python
from task_automator.executor import retry_on_error

@retry_on_error(max_retries=3, delay=2.0, exceptions=(ConnectionError,))
def unreliable_api_call():
    # This will retry up to 3 times on ConnectionError
    response = requests.get("https://api.example.com/data")
    return response.json()
```

### Monitoring

```python
from task_automator.monitor import TaskMonitor, HealthCheck

# Monitor metrics
monitor = TaskMonitor()

# Get statistics
stats = monitor.get_stats(days=7)
print(f"Success rate: {stats['summary']['successful'] / stats['summary']['total_runs']:.2%}")

# Health check
health = HealthCheck.check_scheduler_health(scheduler)
print(f"Status: {health['status']}")
```

## API Reference

### TaskScheduler

- `add_task(task)` - Add a Task object to the scheduler
- `schedule(name, action, ...)` - Create and schedule a new task
- `remove_task(task_id)` - Remove a task from the scheduler
- `start()` - Start the scheduler
- `stop()` - Stop the scheduler
- `get_tasks(status)` - Get all tasks, optionally filtered by status

### Task

- `id` - Unique task identifier
- `name` - Task name
- `action` - Callable to execute
- `priority` - TaskPriority enum value
- `schedule` - Cron expression for recurring tasks
- `max_retries` - Maximum retry attempts
- `timeout` - Execution timeout in seconds
- `dependencies` - List of task IDs that must complete first

## License

MIT License
