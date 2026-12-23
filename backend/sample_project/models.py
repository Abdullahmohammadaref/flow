from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Task:
    id: int
    title: str
    owner: str
    priority: str = "medium"
    completed: bool = False
    created_at: datetime = field(default_factory=datetime.utcnow)
    notes: Optional[str] = None

    def mark_done(self) -> None:
        self.completed = True

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "owner": self.owner,
            "priority": self.priority,
            "completed": self.completed,
            "created_at": self.created_at.isoformat(),
            "notes": self.notes,
        }
