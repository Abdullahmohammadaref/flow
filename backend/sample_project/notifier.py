from models import Task


class ConsoleNotifier:
    def notify_created(self, task: Task) -> str:
        message = f"[INFO] Task #{task.id} '{task.title}' assigned to {task.owner}."
        print(message)
        return message

    def notify_completed(self, task: Task) -> str:
        message = f"[DONE] Task #{task.id} '{task.title}' completed."
        print(message)
        return message
