import importlib
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]

FULL_CHECKS = [
    ("uv", "run", "ruff", "check", "."),
    ("uv", "run", "ruff", "format", "--check", "."),
    ("uv", "run", "pytest"),
]


@pytest.fixture
def verify():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    return importlib.import_module("scripts.verify")


def _is_text_mode(kwargs: dict[str, Any]) -> bool:
    return any(
        kwargs.get(option)
        for option in ("text", "encoding", "errors", "universal_newlines")
    )


def _completed(
    command: tuple[str, ...],
    *,
    returncode: int = 0,
    stdout: str = "",
    stderr: str = "",
    kwargs: dict[str, Any],
) -> subprocess.CompletedProcess:
    if _is_text_mode(kwargs):
        output: str | bytes = stdout
        error: str | bytes = stderr
    else:
        output = stdout.encode("utf-8")
        error = stderr.encode("utf-8")

    if returncode != 0 and kwargs.get("check"):
        raise subprocess.CalledProcessError(
            returncode,
            command,
            output=output,
            stderr=error,
        )

    return subprocess.CompletedProcess(
        command,
        returncode,
        stdout=output,
        stderr=error,
    )


def _install_git_runner(
    monkeypatch: pytest.MonkeyPatch,
    *,
    diff_output: str = "",
    diff_returncode: int = 0,
    rev_parse_returncode: int = 0,
) -> list[tuple[str, ...]]:
    commands: list[tuple[str, ...]] = []

    def fake_run(command: tuple[str, ...], *args: Any, **kwargs: Any):
        cmd = tuple(command)
        commands.append(cmd)

        if cmd and cmd[0] == "git":
            if "diff" in cmd:
                returncode = diff_returncode
                stdout = diff_output if returncode == 0 else ""
                stderr = "" if returncode == 0 else "fatal: git diff failed\n"
            elif "rev-parse" in cmd:
                returncode = rev_parse_returncode
                stdout = "0123456789abcdef\n" if returncode == 0 else ""
                stderr = "" if returncode == 0 else "fatal: needed a single revision\n"
            else:
                returncode = 0
                stdout = ""
                stderr = ""
            return _completed(
                cmd,
                returncode=returncode,
                stdout=stdout,
                stderr=stderr,
                kwargs=kwargs,
            )

        return _completed(cmd, kwargs=kwargs)

    monkeypatch.setattr(subprocess, "run", fake_run)
    return commands


def _non_git_commands(commands: list[tuple[str, ...]]) -> list[tuple[str, ...]]:
    return [command for command in commands if not command or command[0] != "git"]


def test_full_checks_match_contract(verify) -> None:
    assert list(verify.FULL_CHECKS) == FULL_CHECKS


@pytest.mark.parametrize(
    "changed_files",
    (None, [], ["README.md"], ["src/ultimate_orchestrator/app.py"]),
)
def test_all_mode_selects_full_checks_regardless_of_changed_files(
    verify, changed_files
) -> None:
    assert verify.select_checks(changed_files, run_all=True) == FULL_CHECKS


@pytest.mark.parametrize("argv", (["all"], ["--all"]))
def test_main_all_mode_runs_full_checks_even_for_docs_only_diff(
    verify, monkeypatch, argv
) -> None:
    commands = _install_git_runner(monkeypatch, diff_output="README.md\n")

    assert verify.main(argv) == 0
    assert _non_git_commands(commands) == FULL_CHECKS


@pytest.mark.parametrize(
    "changed_files",
    (
        [],
        ["README.md"],
        ["docs/guide.md"],
        ["README.md", "docs/guide.md", "notes.txt", "guide.rst"],
    ),
)
def test_select_checks_skips_checks_for_docs_only_changes(
    verify, changed_files
) -> None:
    assert verify.select_checks(changed_files) == []


@pytest.mark.parametrize(
    "changed_files",
    (
        ["src/ultimate_orchestrator/app.py"],
        ["tests/test_verify_gate.py"],
        ["README.md", "scripts/verify.py"],
        ["justfile"],
    ),
)
def test_select_checks_runs_full_checks_for_code_changes(verify, changed_files) -> None:
    assert verify.select_checks(changed_files) == FULL_CHECKS


@pytest.mark.parametrize(
    ("diff_output", "expected_checks"),
    (
        ("", []),
        ("README.md\n", []),
        ("README.md\ndocs/guide.md\nnotes.txt\n", []),
        ("src/ultimate_orchestrator/app.py\n", FULL_CHECKS),
        ("README.md\nscripts/verify.py\n", FULL_CHECKS),
    ),
)
def test_main_diff_mode_skips_docs_only_changes_and_runs_checks_for_python(
    verify, monkeypatch, diff_output, expected_checks
) -> None:
    commands = _install_git_runner(monkeypatch, diff_output=diff_output)

    assert verify.main([]) == 0
    assert _non_git_commands(commands) == expected_checks


def test_get_changed_files_parses_git_diff_output(verify, monkeypatch) -> None:
    commands = _install_git_runner(
        monkeypatch,
        diff_output="README.md\nsrc/ultimate_orchestrator/app.py\n",
    )

    assert verify.get_changed_files() == [
        "README.md",
        "src/ultimate_orchestrator/app.py",
    ]
    diff_commands = [
        command
        for command in commands
        if command and command[0] == "git" and "diff" in command
    ]
    assert diff_commands
    assert any("origin/main" in " ".join(command) for command in diff_commands)


@pytest.mark.parametrize(
    ("diff_returncode", "rev_parse_returncode"),
    (
        pytest.param(128, 128, id="origin-main-unresolved"),
        pytest.param(128, 0, id="git-diff-failed"),
    ),
)
def test_git_or_ref_failure_falls_back_to_full_checks(
    verify,
    monkeypatch,
    diff_returncode,
    rev_parse_returncode,
) -> None:
    commands = _install_git_runner(
        monkeypatch,
        diff_returncode=diff_returncode,
        rev_parse_returncode=rev_parse_returncode,
    )

    assert verify.get_changed_files() is None
    assert verify.select_checks(None) == FULL_CHECKS
    assert verify.main([]) == 0
    assert _non_git_commands(commands) == FULL_CHECKS


def test_run_checks_stops_and_reports_exact_failing_command(
    verify, monkeypatch, capsys
) -> None:
    failing = FULL_CHECKS[1]
    commands: list[tuple[str, ...]] = []

    def fake_run(command: tuple[str, ...], *args: Any, **kwargs: Any):
        cmd = tuple(command)
        commands.append(cmd)
        returncode = 2 if cmd == failing else 0
        return _completed(
            cmd,
            returncode=returncode,
            stderr="format check failed\n" if returncode else "",
            kwargs=kwargs,
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    result = verify.run_checks(FULL_CHECKS)
    captured = capsys.readouterr()

    assert result != 0
    assert commands == FULL_CHECKS[:2]
    assert "uv run ruff format --check ." in captured.out + captured.err


def test_main_exits_nonzero_and_reports_exact_failing_command(
    verify, monkeypatch, capsys
) -> None:
    failing = FULL_CHECKS[-1]
    commands: list[tuple[str, ...]] = []

    def fake_run(command: tuple[str, ...], *args: Any, **kwargs: Any):
        cmd = tuple(command)
        commands.append(cmd)
        returncode = 1 if cmd == failing else 0
        return _completed(
            cmd,
            returncode=returncode,
            stderr="tests failed\n" if returncode else "",
            kwargs=kwargs,
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    result = verify.main(["all"])
    captured = capsys.readouterr()

    assert result != 0
    assert commands == FULL_CHECKS
    assert "uv run pytest" in captured.out + captured.err
