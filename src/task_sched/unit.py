"""Systemd unit file generation and parsing."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Optional

from .model import Task

SYSTEMD_USER_DIR = Path.home() / ".config" / "systemd" / "user"


def get_unit_path(task_id: str) -> Path:
    """Get the path to a task's unit file."""
    return SYSTEMD_USER_DIR / f"{task_id}.service"


def ensure_systemd_dir() -> None:
    """Ensure systemd user directory exists."""
    SYSTEMD_USER_DIR.mkdir(parents=True, exist_ok=True)


def generate_unit_content(task: Task) -> str:
    """Generate systemd unit file content for a task."""
    # Escape the command for shell inclusion
    escaped_command = task.command.replace("'", "'\\''")

    # Build ExecStart with environment sourcing
    # If there's a callback, we need to capture output
    if task.on_complete:
        escaped_callback = task.on_complete.replace("'", "'\\''")
        exec_start = (
            f"/bin/bash -lc '"
            f'eval "$(direnv export bash)"; '
            f"OUTPUT=$({escaped_command} 2>&1); "
            f"EXIT=$?; "
            f"export TASK_STATUS=$EXIT; "
            f'export TASK_STDOUT="$OUTPUT"; '
            f"{escaped_callback}; "
            f"exit $EXIT"
            f"'"
        )
    else:
        exec_start = f"/bin/bash -lc 'eval \"$(direnv export bash)\"; {escaped_command}'"

    # Working directory
    working_dir = task.working_dir or "%h"

    # Description
    description = f"task-sched: {task.description}" if task.description else "task-sched task"

    # Build the unit file
    lines = task.to_metadata_lines()
    lines.extend(
        [
            "",
            "[Unit]",
            f"Description={description}",
            "",
            "[Service]",
            "Type=oneshot",
            f"WorkingDirectory={working_dir}",
            "Environment=DIRENV_LOG_FORMAT=",
            f"ExecStart={exec_start}",
        ]
    )

    return "\n".join(lines) + "\n"


def parse_unit_file(path: Path) -> Optional[Task]:
    """Parse a task from a systemd unit file."""
    try:
        content = path.read_text()
    except FileNotFoundError:
        return None

    lines = content.split("\n")
    metadata_lines = [line for line in lines if line.startswith("# task-sched:")]

    if not metadata_lines:
        return None

    return Task.from_metadata_lines(metadata_lines)


def list_tasks() -> list[Task]:
    """List all tasks from systemd user directory."""
    tasks: list[Task] = []

    if not SYSTEMD_USER_DIR.exists():
        return tasks

    for unit_file in SYSTEMD_USER_DIR.glob("tsk_*.service"):
        task = parse_unit_file(unit_file)
        if task:
            tasks.append(task)

    return tasks


def create_task(task: Task) -> None:
    """Create and enable a new task."""
    ensure_systemd_dir()

    unit_path = get_unit_path(task.id)

    if unit_path.exists():
        raise FileExistsError(f"Task {task.id} already exists")

    # Write unit file
    content = generate_unit_content(task)
    unit_path.write_text(content)

    # Reload systemd and enable
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    subprocess.run(["systemctl", "--user", "enable", f"{task.id}.service"], check=True)
    subprocess.run(["systemctl", "--user", "start", f"{task.id}.service"], check=False)


def delete_task(task_id: str) -> None:
    """Delete a task."""
    unit_path = get_unit_path(task_id)

    if not unit_path.exists():
        raise FileNotFoundError(f"Task {task_id} not found")

    # Stop and disable first
    subprocess.run(["systemctl", "--user", "stop", f"{task_id}.service"], check=False)
    subprocess.run(["systemctl", "--user", "disable", f"{task_id}.service"], check=False)

    # Remove unit file
    unit_path.unlink()

    # Reload systemd
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)


def run_task_now(task_id: str) -> None:
    """Run a task immediately."""
    result = subprocess.run(
        ["systemctl", "--user", "start", f"{task_id}.service"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Failed to run task: {result.stderr}")


def get_task_logs(task_id: str, lines: int = 20) -> str:
    """Get logs for a task."""
    result = subprocess.run(
        ["journalctl", "--user", "-u", f"{task_id}.service", "-n", str(lines), "--no-pager"],
        capture_output=True,
        text=True,
    )
    return result.stdout


def task_exists(task_id: str) -> bool:
    """Check if a task exists."""
    return get_unit_path(task_id).exists()
