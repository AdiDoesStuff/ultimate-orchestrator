"""Change-aware verification gate for ultimate-orchestrator."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import PurePosixPath

FULL_CHECKS: tuple[tuple[str, ...], ...] = (
    ("uv", "run", "ruff", "check", "."),
    ("uv", "run", "ruff", "format", "--check", "."),
    ("uv", "run", "pytest"),
)

DOC_SUFFIXES: frozenset[str] = frozenset({".md", ".mdx", ".rst", ".txt"})


def _is_doc_path(path: str) -> bool:
    """Return True if the relative path is documentation-only."""
    posix = PurePosixPath(path.replace("\\", "/"))
    if posix.parts and posix.parts[0] == "docs":
        return True
    return posix.suffix.lower() in DOC_SUFFIXES


def _run_git(args: list[str]) -> subprocess.CompletedProcess[str] | None:
    """Run a git command, returning None if git fails to execute."""
    try:
        return subprocess.run(
            ["git", *args],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None


def get_changed_files(base_ref: str = "origin/main") -> list[str] | None:
    """Return changed relative POSIX paths vs base_ref, or None on git/ref failure."""
    rev_check = _run_git(["rev-parse", "--verify", base_ref])
    if rev_check is None or rev_check.returncode != 0:
        return None

    diff_res = _run_git(["diff", "--name-only", base_ref])
    if diff_res is None or diff_res.returncode != 0:
        return None

    untracked_res = _run_git(["ls-files", "--others", "--exclude-standard"])
    if untracked_res is None or untracked_res.returncode != 0:
        return None

    paths: set[str] = set()
    for output in (diff_res.stdout, untracked_res.stdout):
        for line in output.splitlines():
            stripped = line.strip()
            if stripped:
                paths.add(stripped.replace("\\", "/"))

    return sorted(paths)


def select_checks(
    changed_files: list[str] | None,
    *,
    run_all: bool = False,
) -> list[tuple[str, ...]]:
    """Select verification commands based on changed files or override."""
    if run_all or changed_files is None:
        return list(FULL_CHECKS)

    if not changed_files:
        return []

    if all(_is_doc_path(path) for path in changed_files):
        return []

    return list(FULL_CHECKS)


def run_checks(checks: list[tuple[str, ...]]) -> int:
    """Run selected checks sequentially, returning non-zero on first failure."""
    if not checks:
        print("No checks required for changed files.")
        return 0

    for cmd in checks:
        cmd_str = " ".join(cmd)
        print(f"Running: {cmd_str}")
        try:
            result = subprocess.run(list(cmd), check=False)
        except OSError as exc:
            print(f"FAILED: {cmd_str} ({exc})", file=sys.stderr)
            return 1

        if result.returncode != 0:
            print(f"FAILED: {cmd_str} (exit code {result.returncode})", file=sys.stderr)
            return result.returncode

    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the verification gate."""
    parser = argparse.ArgumentParser(
        description="Run change-aware verification checks relative to origin/main."
    )
    parser.add_argument(
        "mode",
        nargs="?",
        choices=("diff", "all"),
        default="diff",
        help="Verification mode: 'diff' (default) or 'all'.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        dest="force_all",
        help="Run all checks regardless of changed files.",
    )
    parser.add_argument(
        "--base",
        default="origin/main",
        help="Base git ref to diff against (default: origin/main).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for change-aware verification."""
    args = parse_args(argv)
    run_all = args.mode == "all" or args.force_all

    changed_files: list[str] | None = None
    if not run_all:
        changed_files = get_changed_files(base_ref=args.base)

    checks = select_checks(changed_files, run_all=run_all)
    return run_checks(checks)


if __name__ == "__main__":
    raise SystemExit(main())
