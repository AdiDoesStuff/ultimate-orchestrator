import json
import sys
from collections.abc import Sequence
from pathlib import Path

REQUIRED_KEYS = frozenset(
    {"issue_id", "effective_mode", "stage", "app_port", "api_port"}
)
ALLOWED_EFFECTIVE_MODES = frozenset({"guided", "gated", "auto"})


def _validate_port(name: str, value: object) -> int:
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or not 1024 <= value <= 65535
    ):
        raise ValueError(f"{name} must be an integer between 1024 and 65535")
    return value


def validate_task_state(path: str | Path) -> dict[str, object]:
    state = json.loads(Path(path).read_text(encoding="utf-8-sig"))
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
    app_port = _validate_port("app_port", state["app_port"])
    api_port = _validate_port("api_port", state["api_port"])
    if app_port == api_port:
        raise ValueError("app_port and api_port must be different")
    return state


def main(argv: Sequence[str | Path] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("Usage: python -m src.state_validator <file>", file=sys.stderr)
        return 1
    try:
        validate_task_state(args[0])
    except (OSError, TypeError, ValueError) as exc:
        print(f"Invalid task state: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
