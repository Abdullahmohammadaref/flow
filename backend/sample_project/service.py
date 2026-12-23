from typing import List, Optional

from config import settings
from models import Task
from repository import TaskRepository
from utils import filter_completed, normalize_title, validate_priority


class TaskService:
    def __init__(self, repo: TaskRepository) -> None:
        self.repo = repo

    def create_task(
        self,
        title: str,
        owner: str,
        priority: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> Task:
        clean_title = normalize_title(title)
        if not clean_title:
            raise ValueError("Task title cannot be empty.")
        chosen_priority = validate_priority(priority or settings.DEFAULT_PRIORITY)
        return self.repo.save(clean_title, owner.strip(), chosen_priority, notes=notes)

    def complete_task(self, task_id: int) -> Task:
        task = self.repo.get(task_id)
        if task is None:
            raise KeyError(f"Task {task_id} not found.")
        task.mark_done()
        return task

    def get_pending_tasks(self) -> List[Task]:
        return filter_completed(self.repo.list_all(), completed=False)

    def get_completed_tasks(self) -> List[Task]:
        return filter_completed(self.repo.list_all(), completed=True)
