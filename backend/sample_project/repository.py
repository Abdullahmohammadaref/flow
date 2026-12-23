from typing import Dict, List, Optional

from config import settings
from models import Task


class TaskRepository:
    def __init__(self) -> None:
        self._tasks: Dict[int, Task] = {}
        self._next_id: int = 1

    def save(self, title: str, owner: str, priority: str, notes: Optional[str] = None) -> Task:
        if len(self._tasks) >= settings.MAX_TASKS:
            raise RuntimeError("Task limit reached.")
        task = Task(
            id=self._next_id,
            title=title,
            owner=owner,
            priority=priority,
            notes=notes,
        )
        self._tasks[task.id] = task
        self._next_id += 1
        return task

    def get(self, task_id: int) -> Optional[Task]:
        return self._tasks.get(task_id)

    def list_all(self) -> List[Task]:
        return list(self._tasks.values())

    def delete(self, task_id: int) -> bool:
        return self._tasks.pop(task_id, None) is not None
