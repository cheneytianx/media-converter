"""任务管理模块：内存级任务队列"""

import threading
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class TaskStatus(str, Enum):
    PENDING = 'pending'
    PROCESSING = 'processing'
    COMPLETED = 'completed'
    FAILED = 'failed'


@dataclass
class Task:
    id: str
    source_filename: str
    source_path: str
    target_ext: str
    output_path: str = ''
    status: TaskStatus = TaskStatus.PENDING
    progress: float = 0.0
    error: str = ''
    created_at: float = field(default_factory=time.time)
    completed_at: Optional[float] = None

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'source_filename': self.source_filename,
            'target_ext': self.target_ext,
            'status': self.status.value,
            'progress': round(self.progress, 1),
            'error': self.error,
            'created_at': self.created_at,
            'completed_at': self.completed_at,
        }


class TaskManager:
    def __init__(self):
        self._tasks: dict[str, Task] = {}
        self._lock = threading.Lock()

    def create_task(
        self,
        source_filename: str,
        source_path: str,
        target_ext: str,
        output_path: str,
    ) -> Task:
        task = Task(
            id=uuid.uuid4().hex[:12],
            source_filename=source_filename,
            source_path=source_path,
            target_ext=target_ext,
            output_path=output_path,
        )
        with self._lock:
            self._tasks[task.id] = task
        return task

    def get_task(self, task_id: str) -> Optional[Task]:
        with self._lock:
            return self._tasks.get(task_id)

    def update_progress(self, task_id: str, progress: float):
        with self._lock:
            task = self._tasks.get(task_id)
            if task:
                task.progress = progress

    def mark_completed(self, task_id: str):
        with self._lock:
            task = self._tasks.get(task_id)
            if task:
                task.status = TaskStatus.COMPLETED
                task.progress = 100.0
                task.completed_at = time.time()

    def mark_failed(self, task_id: str, error: str):
        with self._lock:
            task = self._tasks.get(task_id)
            if task:
                task.status = TaskStatus.FAILED
                task.error = error
                task.completed_at = time.time()

    def mark_processing(self, task_id: str):
        with self._lock:
            task = self._tasks.get(task_id)
            if task:
                task.status = TaskStatus.PROCESSING

    def cleanup_old_tasks(self, max_age_seconds: int = 3600):
        """清理过期任务"""
        now = time.time()
        with self._lock:
            expired = [
                tid for tid, t in self._tasks.items()
                if now - t.created_at > max_age_seconds
            ]
            for tid in expired:
                del self._tasks[tid]
