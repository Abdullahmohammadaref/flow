from repository import TaskRepository
from service import TaskService


def test_create_and_complete_task() -> None:
    service = TaskService(TaskRepository())
    task = service.create_task("Write tests", "alice", priority="high")
    assert task.id == 1
    assert len(service.get_pending_tasks()) == 1

    service.complete_task(task.id)
    assert len(service.get_pending_tasks()) == 0
    assert len(service.get_completed_tasks()) == 1
