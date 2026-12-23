from config import settings
from notifier import ConsoleNotifier
from repository import TaskRepository
from routes import TaskController
from service import TaskService


def create_app() -> TaskController:
    repo = TaskRepository()
    service = TaskService(repo)
    return TaskController(service)


def main() -> None:
    controller = create_app()
    notifier = ConsoleNotifier()
    result = controller.handle_create(
        {"title": f"Bootstrap {settings.APP_NAME}", "owner": "dev", "priority": "high"}
    )
    print(result)
    print(controller.handle_list_pending())
    assert notifier is not None


if __name__ == "__main__":
    main()
