from typing import Iterable


ALLOWED_PRIORITIES = {"low", "medium", "high"}


def normalize_title(title: str) -> str:
    return " ".join(title.strip().split())


def validate_priority(priority: str) -> str:
    cleaned = priority.strip().lower()
    if cleaned not in ALLOWED_PRIORITIES:
        raise ValueError(f"Invalid priority: {priority}")
    return cleaned


def filter_completed(tasks: Iterable, completed: bool) -> list:
    return [task for task in tasks if task.completed == completed]
