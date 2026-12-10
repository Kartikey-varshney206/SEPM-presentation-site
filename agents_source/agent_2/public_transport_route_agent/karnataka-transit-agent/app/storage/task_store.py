import json
import os
from typing import Dict, List, Optional
from datetime import datetime
from app.models.task import TaskState


class TaskStore:
    """
    Storage layer for active and historical tasks.
    Maintains structured task state and event logs.
    """
    def __init__(self, data_dir: str = "./data"):
        self._tasks: Dict[str, TaskState] = {}
        self.data_dir = data_dir
        os.makedirs(self.data_dir, exist_ok=True)

    def save(self, task: TaskState) -> TaskState:
        self._tasks[task.task_id] = task
        # Optional persistence dump
        try:
            filepath = os.path.join(self.data_dir, f"{task.task_id}.json")
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(task.model_dump_json(indent=2))
        except Exception:
            pass  # Fallback to in-memory if write fails
        return task

    def get(self, task_id: str) -> Optional[TaskState]:
        if task_id in self._tasks:
            return self._tasks[task_id]
        filepath = os.path.join(self.data_dir, f"{task_id}.json")
        if os.path.exists(filepath):
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    task = TaskState.model_validate(data)
                    self._tasks[task.task_id] = task
                    return task
            except Exception:
                return None
        return None

    def list(self) -> List[TaskState]:
        return sorted(self._tasks.values(), key=lambda t: t.created_at, reverse=True)

    def clear(self):
        self._tasks.clear()


task_store = TaskStore()
