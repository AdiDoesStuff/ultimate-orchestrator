import json
import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from state_validator import validate_task_state

VALID_STATE: dict[str, Any] = {
    "issue_id": 6,
    "effective_mode": "gated",
    "stage": "orchestrated",
    "app_port": 8006,
    "api_port": 9006,
}


def write_state(tmp_path: Path, state: object) -> Path:
    state_path = tmp_path / ".task-state.json"
    state_path.write_text(json.dumps(state), encoding="utf-8")
    return state_path


@pytest.mark.parametrize("effective_mode", ("guided", "gated", "auto"))
def test_returns_parsed_state(tmp_path: Path, effective_mode: str) -> None:
    state = VALID_STATE | {"effective_mode": effective_mode}
    state_path = write_state(tmp_path, state)

    assert validate_task_state(state_path) == state


@pytest.mark.parametrize(
    "missing_key",
    ("issue_id", "effective_mode", "stage", "app_port", "api_port"),
)
def test_raises_value_error_when_required_key_is_missing(
    tmp_path: Path, missing_key: str
) -> None:
    state = VALID_STATE.copy()
    del state[missing_key]
    state_path = write_state(tmp_path, state)

    with pytest.raises(ValueError):
        validate_task_state(state_path)


@pytest.mark.parametrize("effective_mode", ("manual", "GATED", ""))
def test_raises_value_error_when_effective_mode_is_invalid(
    tmp_path: Path, effective_mode: str
) -> None:
    state = VALID_STATE | {"effective_mode": effective_mode}
    state_path = write_state(tmp_path, state)

    with pytest.raises(ValueError):
        validate_task_state(state_path)


@pytest.mark.parametrize(
    "state",
    (
        [],
        ["issue_id", "effective_mode", "stage", "app_port", "api_port"],
        "not an object",
        None,
        6,
    ),
)
def test_raises_type_error_when_json_root_is_not_object(
    tmp_path: Path, state: object
) -> None:
    state_path = write_state(tmp_path, state)

    with pytest.raises(TypeError):
        validate_task_state(state_path)
