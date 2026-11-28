#!/usr/bin/env python3
"""Update the local office monitor state from an agent status event."""

import argparse
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def update_office(
    role: str,
    workspace: str,
    status: str,
    task: str,
    model: str,
    log_msg: str,
    state_path: Path,
) -> None:
    """Persist an agent status and append a timestamped, bounded log entry."""
    state: dict[str, Any] = {"agents": {}, "approval_gates": [], "logs": []}
    if state_path.exists():
        with state_path.open(encoding="utf-8") as state_file:
            loaded = json.load(state_file)
        if not isinstance(loaded, dict):
            raise ValueError(f"Office state at {state_path} must be a JSON object")
        state.update(loaded)

    timestamp = datetime.now(timezone.utc).isoformat()
    state.setdefault("agents", {})[role] = {
        "workspace": workspace,
        "status": status,
        "task": task,
        "model": model,
        "updated_at": timestamp,
    }
    logs = state.setdefault("logs", [])
    if not isinstance(logs, list):
        raise ValueError("office_state.json 'logs' property must be a list")
    logs.append(
        {
            "timestamp": timestamp,
            "role": role,
            "workspace": workspace,
            "status": status,
            "task": task,
            "model": model,
            "message": log_msg,
        }
    )
    state["logs"] = logs[-50:]

    state_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=state_path.parent, delete=False
        ) as state_file:
            temporary_path = state_file.name
            json.dump(state, state_file, indent=2, ensure_ascii=False)
            state_file.write("\n")
        os.replace(temporary_path, state_path)
    finally:
        if temporary_path and os.path.exists(temporary_path):
            os.unlink(temporary_path)


def main() -> None:
    """Parse the six agent event fields and update office_state.json."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role")
    parser.add_argument("workspace")
    parser.add_argument("status")
    parser.add_argument("task")
    parser.add_argument("model")
    parser.add_argument("log_msg")
    args = parser.parse_args()
    repository_root = Path(__file__).resolve().parents[2]
    update_office(
        args.role,
        args.workspace,
        args.status,
        args.task,
        args.model,
        args.log_msg,
        repository_root / "office_monitor" / "office_state.json",
    )


if __name__ == "__main__":
    main()
