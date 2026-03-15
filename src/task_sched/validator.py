"""Bash and cron validation."""

from __future__ import annotations

import subprocess
from typing import Optional

from croniter import croniter


def validate_bash_syntax(command: str) -> tuple[bool, Optional[str]]:
    """
    Validate bash command syntax using bash -n.

    Returns (is_valid, error_message)
    """
    result = subprocess.run(
        ["bash", "-n", "-c", command],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        return False, result.stderr.strip()

    return True, None


def validate_cron_expression(schedule: str) -> tuple[bool, Optional[str]]:
    """
    Validate cron expression using croniter.

    Returns (is_valid, error_message)
    """
    try:
        # croniter expects cron format, validate by checking next run
        cron = croniter(schedule)
        next_run = cron.get_next()
        if next_run:
            return True, None
        return False, "Could not calculate next run time"
    except (KeyError, ValueError) as e:
        return False, str(e)


def validate_command(command: str) -> tuple[bool, Optional[str]]:
    """
    Validate a shell command before scheduling.

    Returns (is_valid, error_message)
    """
    # Check for empty command
    if not command or not command.strip():
        return False, "Command cannot be empty"

    # Validate bash syntax
    is_valid, error = validate_bash_syntax(command)
    if not is_valid:
        return False, f"Bash syntax error: {error}"

    return True, None


def validate_schedule(schedule: str) -> tuple[bool, Optional[str]]:
    """
    Validate a cron schedule expression.

    Returns (is_valid, error_message)
    """
    # Check for empty schedule
    if not schedule or not schedule.strip():
        return False, "Schedule cannot be empty"

    # Validate cron expression
    is_valid, error = validate_cron_expression(schedule)
    if not is_valid:
        return False, f"Invalid cron expression: {error}"

    return True, None
