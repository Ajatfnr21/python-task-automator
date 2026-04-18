#!/usr/bin/env python3
"""Basic usage example for Task Automator."""

import time
import random
from datetime import datetime, timedelta

import sys
sys.path.insert(0, '..')

from task_automator import TaskScheduler, TaskPriority
from task_automator.monitor import TaskMonitor, HealthCheck


def send_notification(user: str, message: str):
    """Simulate sending a notification."""
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 📧 Notification to {user}: {message}")
    time.sleep(1)
    return True


def process_data(batch_id: int):
    """Simulate data processing."""
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 📊 Processing batch {batch_id}...")
    time.sleep(random.uniform(2, 4))
    
    if random.random() < 0.2:  # 20% failure rate
        raise Exception(f"Processing failed for batch {batch_id}")
    
    print(f"[{datetime.now().strftime('%H:%M:%S')}] ✅ Batch {batch_id} completed")
    return batch_id


def backup_database():
    """Simulate database backup."""
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 💾 Starting database backup...")
    time.sleep(3)
    print(f"[{datetime.now().strftime('%H:%M:%S')}] ✅ Backup completed")
    return True


def main():
    """Run the example."""
    print("=" * 60)
    print("Task Automator - Basic Usage Example")
    print("=" * 60)
    
    # Create scheduler
    scheduler = TaskScheduler(max_concurrent=3)
    
    # Schedule immediate tasks
    print("\n📋 Scheduling tasks...")
    
    scheduler.schedule(
        name="Notify Admin",
        action=send_notification,
        args=("admin", "System starting up"),
        priority=TaskPriority.CRITICAL
    )
    
    # Schedule batch processing tasks
    for i in range(5):
        scheduler.schedule(
            name=f"Process Batch {i+1}",
            action=process_data,
            args=(i+1,),
            priority=TaskPriority.HIGH,
            max_retries=2,
            retry_delay=1
        )
    
    # Schedule future task
    future_time = datetime.now() + timedelta(seconds=15)
    scheduler.schedule(
        name="Scheduled Backup",
        action=backup_database,
        priority=TaskPriority.MEDIUM,
        run_at=future_time
    )
    
    # Schedule recurring task (every minute for demo)
    scheduler.schedule(
        name="Heartbeat Check",
        action=send_notification,
        args=("monitoring", "System heartbeat"),
        priority=TaskPriority.LOW,
        schedule="* * * * *"  # Every minute
    )
    
    # Start scheduler
    print(f"\n🚀 Starting scheduler with {len(scheduler.get_tasks())} tasks...")
    print("Press Ctrl+C to stop\n")
    
    scheduler.start()
    
    # Monitor
    monitor = TaskMonitor()
    
    try:
        counter = 0
        while counter < 30:  # Run for 30 seconds
            time.sleep(5)
            counter += 5
            
            # Show status
            tasks = scheduler.get_tasks()
            pending = len([t for t in tasks if t.status.value == 'pending'])
            running = len([t for t in tasks if t.status.value == 'running'])
            completed = len([t for t in tasks if t.status.value == 'completed'])
            failed = len([t for t in tasks if t.status.value == 'failed'])
            
            print(f"\n📈 Status: {pending} pending, {running} running, {completed} completed, {failed} failed")
            
            # Health check every 10 seconds
            if counter % 10 == 0:
                health = HealthCheck.check_scheduler_health(scheduler)
                print(f"🏥 Health: {health['status'].upper()}")
    
    except KeyboardInterrupt:
        print("\n\n⚠️  Stopping scheduler...")
    
    scheduler.stop()
    
    # Final stats
    print("\n📊 Final Statistics:")
    stats = monitor.get_stats(days=1)
    if stats['summary']['total_runs']:
        success_rate = (stats['summary']['successful'] / stats['summary']['total_runs']) * 100
        print(f"   Success rate: {success_rate:.1f}%")
        print(f"   Avg duration: {stats['summary']['avg_duration']:.0f}ms")
    
    print("\n✨ Done!")


if __name__ == "__main__":
    main()
