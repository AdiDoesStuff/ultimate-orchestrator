import json
from pathlib import Path

REQUIRED_KEYS = frozenset(
    {"issue_id", "effective_mode", "stage", "app_port", "api_port"}
)
ALLOWED_EFFECTIVE_MODES = frozenset({"guided", "gated", "auto"})


def validate_task_state(path: str | Path) -> dict[str, object]:
    state = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(state, dict):
        raise TypeError("Task state must be a JSON object")
    missing_keys = REQUIRED_KEYS - set(state)
    if missing_keys:
        missing = ", ".join(sorted(missing_keys))
        raise ValueError(f"Missing required keys: {missing}")
    effective_mode = state["effective_mode"]
    if (
        not isinstance(effective_mode, str)
        or effective_mode not in ALLOWED_EFFECTIVE_MODES
    ):
        raise ValueError(f"Invalid effective_mode: {effective_mode!r}")
    return state
