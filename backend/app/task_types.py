"""任务定义类型。"""

from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class TaskDefinition:
    id: str
    name: str
    role: str
    permission: str
    description: str
    example: str
    keywords: tuple[str, ...]
    handler: Callable[[dict[str, Any]], dict[str, Any]]

    def metadata(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "role": self.role,
            "permission": self.permission,
            "description": self.description,
            "example": self.example,
        }
