import json
import subprocess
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


REPO_ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "src.state_validator", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_accepts_port_range_boundaries(tmp_path: Path) -> None:
    states = (
        VALID_STATE | {"app_port": 1024, "api_port": 65535},
        VALID_STATE | {"app_port": 65535, "api_port": 1024},
    )
    for state in states:
        state_path = write_state(tmp_path, state)
        assert validate_task_state(state_path) == state


def test_reads_utf8_bom_state_file(tmp_path: Path) -> None:
    state_path = tmp_path / ".task-state.json"
    state_path.write_text(json.dumps(VALID_STATE), encoding="utf-8-sig")

    assert validate_task_state(state_path) == VALID_STATE


@pytest.mark.parametrize("port_key", ("app_port", "api_port"))
@pytest.mark.parametrize("invalid_port", (80, 1023, 65536, 70000))
def test_raises_value_error_when_port_is_out_of_range(
    tmp_path: Path, port_key: str, invalid_port: int
) -> None:
    state = VALID_STATE | {port_key: invalid_port}
    state_path = write_state(tmp_path, state)

    with pytest.raises(ValueError):
        validate_task_state(state_path)


@pytest.mark.parametrize("port_key", ("app_port", "api_port"))
@pytest.mark.parametrize("invalid_port", (True, False))
def test_raises_value_error_when_port_is_boolean(
    tmp_path: Path, port_key: str, invalid_port: bool
) -> None:
    state = VALID_STATE | {port_key: invalid_port}
    state_path = write_state(tmp_path, state)

    with pytest.raises(ValueError):
        validate_task_state(state_path)


@pytest.mark.parametrize("port_key", ("app_port", "api_port"))
@pytest.mark.parametrize("invalid_port", (8006.0, "8006", None))
def test_raises_value_error_when_port_is_not_an_integer(
    tmp_path: Path, port_key: str, invalid_port: object
) -> None:
    state = VALID_STATE | {port_key: invalid_port}
    state_path = write_state(tmp_path, state)

    with pytest.raises(ValueError):
        validate_task_state(state_path)


def test_raises_value_error_when_ports_are_equal(tmp_path: Path) -> None:
    state = VALID_STATE | {"app_port": 8006, "api_port": 8006}
    state_path = write_state(tmp_path, state)

    with pytest.raises(ValueError):
        validate_task_state(state_path)


def test_cli_exits_0_for_valid_state(tmp_path: Path) -> None:
    state_path = write_state(tmp_path, VALID_STATE)
    result = run_cli(str(state_path))

    assert result.returncode == 0
    assert result.stderr == ""


@pytest.mark.parametrize(
    "invalid_state",
    (
        VALID_STATE | {"app_port": 80},
        VALID_STATE | {"app_port": 70000},
        VALID_STATE | {"app_port": 8006, "api_port": 8006},
        VALID_STATE | {"app_port": True},
    ),
)
def test_cli_exits_1_with_message_for_invalid_ports(
    tmp_path: Path, invalid_state: dict[str, Any]
) -> None:
    state_path = write_state(tmp_path, invalid_state)
    result = run_cli(str(state_path))

    assert result.returncode == 1
    assert result.stderr.strip()


def test_cli_exits_1_with_message_for_invalid_json(tmp_path: Path) -> None:
    state_path = tmp_path / ".task-state.json"
    state_path.write_text("{not valid json", encoding="utf-8")
    result = run_cli(str(state_path))

    assert result.returncode == 1
    assert result.stderr.strip()


def test_cli_exits_1_with_message_for_non_object_root(tmp_path: Path) -> None:
    state_path = write_state(tmp_path, [])
    result = run_cli(str(state_path))

    assert result.returncode == 1
    assert result.stderr.strip()


def test_cli_exits_1_with_message_for_missing_file(tmp_path: Path) -> None:
    result = run_cli(str(tmp_path / "missing.json"))

    assert result.returncode == 1
    assert result.stderr.strip()


@pytest.mark.parametrize("args", ((), ("one.json", "two.json")))
def test_cli_exits_1_with_usage_for_invalid_argument_count(
    args: tuple[str, ...],
) -> None:
    result = run_cli(*args)

    assert result.returncode == 1
    assert "Usage:" in result.stderr
