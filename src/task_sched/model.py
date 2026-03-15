"""Task data models."""

from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class Task(BaseModel):
    """Represents a scheduled task."""

    id: str = Field(description="Unique task identifier (e.g., tsk_abc123)")
    command: str = Field(description="Shell command to execute")
    schedule: str = Field(description="Cron schedule expression")
    working_dir: Optional[str] = Field(default=None, description="Working directory")
    description: Optional[str] = Field(default=None, description="Human-readable description")
    on_complete: Optional[str] = Field(default=None, description="Callback command on completion")

    @field_validator("schedule")
    @classmethod
    def validate_cron(cls, v: str) -> str:
        """Validate cron expression format."""
        if not v.strip():
            raise ValueError("Schedule cannot be empty")
        # Basic validation - croniter will do full validation
        parts = v.strip().split()
        if len(parts) != 5:
            raise ValueError("Cron expression must have exactly 5 fields")
        return v.strip()

    @field_validator("id")
    @classmethod
    def validate_id(cls, v: str) -> str:
        """Validate task ID format."""
        if not re.match(r"^tsk_[a-zA-Z0-9]+$", v):
            raise ValueError("Task ID must match pattern tsk_<alphanumeric>")
        return v

    def to_metadata_lines(self) -> list[str]:
        """Generate metadata header lines for unit file."""
        lines = [
            f"# task-sched: id={self.id}",
            f"# task-sched: command={self.command}",
            f"# task-sched: schedule={self.schedule}",
        ]
        if self.working_dir:
            lines.append(f"# task-sched: working_dir={self.working_dir}")
        if self.description:
            lines.append(f"# task-sched: description={self.description}")
        if self.on_complete:
            lines.append(f"# task-sched: on_complete={self.on_complete}")
        return lines

    @classmethod
    def from_metadata_lines(cls, lines: list[str]) -> Optional[Task]:
        """Parse task from metadata header lines."""
        data: dict[str, str] = {}
        for line in lines:
            match = re.match(r"# task-sched: (\w+)=(.+)", line)
            if match:
                key, value = match.groups()
                data[key] = value

        if not data.get("id") or not data.get("command") or not data.get("schedule"):
            return None

        return cls(
            id=data["id"],
            command=data["command"],
            schedule=data["schedule"],
            working_dir=data.get("working_dir"),
            description=data.get("description"),
            on_complete=data.get("on_complete"),
        )


# Preset schedules
PRESETS: dict[str, str] = {
    "minutely": "* * * * *",
    "hourly": "0 * * * *",
    "daily": "0 0 * * *",
    "weekly": "0 0 * * 0",
}
