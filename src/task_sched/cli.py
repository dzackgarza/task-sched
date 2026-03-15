"""CLI for task-sched."""

from __future__ import annotations

import secrets
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from . import unit
from .model import PRESETS, Task
from .validator import validate_command, validate_schedule

app = typer.Typer(
    name="task-sched",
    help="CLI for managing systemd scheduled tasks",
    add_completion=False,
)
console = Console()


def generate_task_id() -> str:
    """Generate a unique task ID."""
    return f"tsk_{secrets.token_hex(4)}"


def resolve_schedule(schedule: str) -> str:
    """Resolve preset schedule to cron expression."""
    return PRESETS.get(schedule, schedule)


@app.command()
def add(
    command: str = typer.Option(..., "--command", "-c", help="Shell command to execute"),
    schedule: str = typer.Option(
        ..., "--schedule", "-s", help="Cron expression or preset (minutely, hourly, daily, weekly)"
    ),
    working_dir: Optional[str] = typer.Option(
        None, "--working-dir", "-d", help="Working directory"
    ),
    description: Optional[str] = typer.Option(None, "--description", help="Task description"),
    on_complete: Optional[str] = typer.Option(
        None, "--on-complete", help="Callback command on completion"
    ),
) -> None:
    """Add a new scheduled task."""
    # Resolve preset
    schedule = resolve_schedule(schedule)

    # Validate command
    is_valid, error = validate_command(command)
    if not is_valid:
        console.print(f"[red]Error:[/red] {error}")
        raise typer.Exit(1)

    # Validate schedule
    is_valid, error = validate_schedule(schedule)
    if not is_valid:
        console.print(f"[red]Error:[/red] {error}")
        raise typer.Exit(1)

    # Generate task ID
    task_id = generate_task_id()

    # Create task
    task = Task(
        id=task_id,
        command=command,
        schedule=schedule,
        working_dir=working_dir,
        description=description,
        on_complete=on_complete,
    )

    try:
        unit.create_task(task)
        console.print(f"[green]Created task {task_id}[/green]")
        console.print(f"  Command: {command}")
        console.print(f"  Schedule: {schedule}")
    except Exception as e:
        console.print(f"[red]Error creating task:[/red] {e}")
        raise typer.Exit(1)


@app.command("list")
def list_tasks(
    json_output: bool = typer.Option(False, "--json", help="Output as JSON"),
) -> None:
    """List all scheduled tasks."""
    tasks = unit.list_tasks()

    if json_output:
        import json

        console.print(json.dumps([task.model_dump() for task in tasks], indent=2))
        return

    if not tasks:
        console.print("[yellow]No tasks found[/yellow]")
        return

    table = Table(title="Scheduled Tasks")
    table.add_column("ID", style="cyan")
    table.add_column("Command", style="white", max_width=40)
    table.add_column("Schedule", style="magenta")
    table.add_column("Description", style="dim")

    for task in tasks:
        table.add_row(
            task.id,
            task.command[:40] + "..." if len(task.command) > 40 else task.command,
            task.schedule,
            task.description or "-",
        )

    console.print(table)


@app.command()
def remove(
    task_id: str = typer.Argument(..., help="Task ID to remove"),
    force: bool = typer.Option(False, "--force", "-f", help="Skip confirmation"),
) -> None:
    """Remove a scheduled task."""
    if not unit.task_exists(task_id):
        console.print(f"[red]Error:[/red] Task {task_id} not found")
        raise typer.Exit(1)

    if not force:
        confirm = typer.confirm(f"Remove task {task_id}?")
        if not confirm:
            console.print("[yellow]Cancelled[/yellow]")
            return

    try:
        unit.delete_task(task_id)
        console.print(f"[green]Removed task {task_id}[/green]")
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


@app.command()
def edit(
    task_id: str = typer.Argument(..., help="Task ID to edit"),
    command: Optional[str] = typer.Option(None, "--command", "-c", help="New command"),
    schedule: Optional[str] = typer.Option(None, "--schedule", "-s", help="New schedule"),
    working_dir: Optional[str] = typer.Option(
        None, "--working-dir", "-d", help="New working directory"
    ),
    description: Optional[str] = typer.Option(None, "--description", help="New description"),
) -> None:
    """Edit an existing task."""
    # Get existing task
    task = None
    for t in unit.list_tasks():
        if t.id == task_id:
            task = t
            break

    if not task:
        console.print(f"[red]Error:[/red] Task {task_id} not found")
        raise typer.Exit(1)

    # Update fields
    if command:
        is_valid, error = validate_command(command)
        if not is_valid:
            console.print(f"[red]Error:[/red] {error}")
            raise typer.Exit(1)
        task.command = command

    if schedule:
        schedule = resolve_schedule(schedule)
        is_valid, error = validate_schedule(schedule)
        if not is_valid:
            console.print(f"[red]Error:[/red] {error}")
            raise typer.Exit(1)
        task.schedule = schedule

    if working_dir is not None:
        task.working_dir = working_dir

    if description is not None:
        task.description = description

    # Delete old and create new
    try:
        unit.delete_task(task_id)
        unit.create_task(task)
        console.print(f"[green]Updated task {task_id}[/green]")
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


@app.command()
def run(
    task_id: str = typer.Argument(..., help="Task ID to run"),
) -> None:
    """Run a task immediately."""
    if not unit.task_exists(task_id):
        console.print(f"[red]Error:[/red] Task {task_id} not found")
        raise typer.Exit(1)

    try:
        unit.run_task_now(task_id)
        console.print(f"[green]Started task {task_id}[/green]")
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


@app.command()
def log(
    task_id: str = typer.Argument(..., help="Task ID"),
    lines: int = typer.Option(20, "--lines", "-n", help="Number of log lines"),
) -> None:
    """View logs for a task."""
    if not unit.task_exists(task_id):
        console.print(f"[red]Error:[/red] Task {task_id} not found")
        raise typer.Exit(1)

    logs = unit.get_task_logs(task_id, lines)
    console.print(logs)


if __name__ == "__main__":
    app()
