"""Tests for task-sched - high-quality verification."""

from datetime import datetime, timezone

from croniter import croniter
import pytest

from task_sched.model import Task, PRESETS
from task_sched.validator import validate_command, validate_schedule


class TestModel:
    """Tests for Task model - proving correctness via invariants."""

    def test_task_id_format_validation(self):
        """Test Pydantic rejects invalid ID formats."""
        # Valid IDs should work
        Task(id="tsk_abc123", command="echo x", schedule="0 * * * *")
        Task(id="tsk_1", command="echo x", schedule="0 * * * *")

        # Invalid IDs should raise
        with pytest.raises(ValueError, match="Task ID must match pattern"):
            Task(id="tsk-123", command="echo x", schedule="0 * * * *")

        with pytest.raises(ValueError, match="Task ID must match pattern"):
            Task(id="123", command="echo x", schedule="0 * * * *")

        with pytest.raises(ValueError, match="Task ID must match pattern"):
            Task(id="task_abc", command="echo x", schedule="0 * * * *")

    def test_cron_field_count_validation(self):
        """Test Pydantic rejects cron with wrong field count."""
        # Valid: 5 fields
        Task(id="tsk_x", command="echo x", schedule="0 * * * *")

        # Invalid: wrong field counts
        with pytest.raises(ValueError, match="exactly 5 fields"):
            Task(id="tsk_x", command="echo x", schedule="* * *")

        with pytest.raises(ValueError, match="exactly 5 fields"):
            Task(id="tsk_x", command="echo x", schedule="0 * * * * *")

    def test_metadata_roundtrip(self):
        """Test metadata survives generate -> parse cycle."""
        original = Task(
            id="tsk_roundtrip",
            command="echo 'hello world'",
            schedule="0 9 * * 1",
            working_dir="/home/user",
            description="Weekly backup",
            on_complete="notify-send done",
        )

        # Generate metadata lines
        lines = original.to_metadata_lines()

        # Parse back
        parsed = Task.from_metadata_lines(lines)

        # All fields preserved
        assert parsed is not None
        assert parsed.id == original.id
        assert parsed.command == original.command
        assert parsed.schedule == original.schedule
        assert parsed.working_dir == original.working_dir
        assert parsed.description == original.description
        assert parsed.on_complete == original.on_complete

    def test_metadata_roundtrip_minimal(self):
        """Test minimal task (no optional fields) roundtrips."""
        original = Task(
            id="tsk_minimal",
            command="date >> /tmp/log",
            schedule="*/15 * * * *",
        )

        lines = original.to_metadata_lines()
        parsed = Task.from_metadata_lines(lines)

        assert parsed is not None
        assert parsed.id == "tsk_minimal"
        assert parsed.command == "date >> /tmp/log"
        assert parsed.schedule == "*/15 * * * *"
        assert parsed.working_dir is None
        assert parsed.description is None


class TestPresets:
    """Tests for schedule presets - proving canonical values."""

    def test_preset_croniter_compatible(self):
        """Verify presets produce valid croniter schedules."""
        for name, expr in PRESETS.items():
            # Each preset must parse without error
            cron = croniter(expr)

            # Next 3 runs should all be increasing
            runs = [cron.get_next() for _ in range(3)]
            assert runs[0] < runs[1] < runs[2], f"{name} doesn't advance"

            # Next run should be in the future
            now = datetime.now(timezone.utc).timestamp()
            assert runs[0] > now, f"{name} next run is past"

    def test_hourly_runs_each_hour(self):
        """Verify hourly fires at minute 0 of each hour."""
        cron = croniter(PRESETS["hourly"])
        for _ in range(5):
            ts = cron.get_next()
            from datetime import datetime

            dt = datetime.fromtimestamp(ts, tz=timezone.utc)
            assert dt.minute == 0, "hourly should fire at minute 0"
            assert dt.second == 0, "hourly should fire at second 0"

    def test_daily_runs_at_midnight(self):
        """Verify daily fires at 00:00."""
        cron = croniter(PRESETS["daily"])
        ts = cron.get_next()
        dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        assert dt.hour == 0
        assert dt.minute == 0
        assert dt.second == 0


class TestValidator:
    """Tests for validators - proving real behavior."""

    def test_bash_syntax_rejects_unclosed_paren(self):
        """Invalid bash should be caught."""
        is_valid, error = validate_command("echo $((1 + 2")  # unclosed
        assert is_valid is False
        assert error is not None

    def test_bash_syntax_rejects_unclosed_quote(self):
        """Unclosed quotes should be caught."""
        is_valid, error = validate_command("echo 'hello")
        assert is_valid is False

    def test_bash_syntax_accepts_complex_script(self):
        """Complex valid bash should pass."""
        script = """
        if [ -f "$1" ]; then
            cat "$1" | wc -l
        fi
        """
        is_valid, error = validate_command(script)
        assert is_valid is True

    def test_bash_syntax_accepts_pipes_and_redirects(self):
        """Pipes and redirects should pass validation."""
        is_valid, error = validate_command("grep error /var/log/syslog | tail -n 10 >> /tmp/errors")
        assert is_valid is True

    def test_croniter_produces_future_times(self):
        """Validate cron produces future timestamps as oracle."""
        from croniter import croniter

        is_valid, error = validate_schedule("*/5 * * * *")
        assert is_valid is True

        # As oracle: croniter.get_next() must return future time
        cron = croniter("*/5 * * * *")
        next_run = cron.get_next()
        now = datetime.now(timezone.utc).timestamp()
        assert next_run > now, "Next run must be in future"

    def test_cron_rejects_invalid_expression(self):
        """Invalid cron should be rejected."""
        is_valid, error = validate_schedule("not a cron")
        assert is_valid is False
        assert error is not None

    def test_cron_rejects_nonsense_fields(self):
        """Nonsense cron fields should be rejected."""
        is_valid, error = validate_schedule("99 99 99 99 99")
        assert is_valid is False

    def test_cron_accepts_standard_expressions(self):
        """Standard cron expressions should pass."""
        test_cases = [
            "0 * * * *",  # hourly
            "*/15 * * * *",  # every 15 min
            "0 0 1 * *",  # monthly
            "0 0 * * 0",  # weekly
        ]
        for expr in test_cases:
            is_valid, error = validate_schedule(expr)
            assert is_valid is True, f"Failed: {expr}"
