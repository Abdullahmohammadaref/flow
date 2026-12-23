from typing import Dict

from service import TaskService


class TaskController:
    def __init__(self, service: TaskService) -> None:
        self.service = service

    def handle_create(self, payload: Dict) -> Dict:
        task = self.service.create_task(
            title=payload.get("title", ""),
            owner=payload.get("owner", "anonymous"),
            priority=payload.get("priority"),
            notes=payload.get("notes"),
        )
        return {"status": "created", "task": task.to_dict()}

    def handle_complete(self, task_id: int) -> Dict:
        task = self.service.complete_task(task_id)
        return {"status": "completed", "task": task.to_dict()}

    def handle_list_pending(self) -> Dict:
        tasks = [task.to_dict() for task in self.service.get_pending_tasks()]
        return {"count": len(tasks), "tasks": tasks}
