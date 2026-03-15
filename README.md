# task-sched

CLI tool for managing systemd scheduled tasks.

## Installation

```bash
cd task-sched
uv sync
just install
```

## Usage

```bash
# Add a task
task-sched add --command "echo hello" --schedule "hourly"

# List tasks
task-sched list

# Run a task now
task-sched run tsk_abc123

# View logs
task-sched log tsk_abc123

# Remove a task
task-sched remove tsk_abc123
```

## Presets

- `minutely` — `* * * *`
- `hourly` — `0 * * *`
- `daily` — `0 0 * *`
- `weekly` — `0 0 * 0`
