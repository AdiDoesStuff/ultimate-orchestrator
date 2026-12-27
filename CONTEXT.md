# CONTEXT.md

Domain terms, architecture boundaries and invariants for **ultimate-orchestrator**.

## Purpose
Demo and validation repository for the Dual-Agent Cockpit workflow (`justfile`, CI, ruleset, change-aware verification gate, and task-state validation).

## Key Terms and Invariants
- Add terms here during Stage 1 (Grill).

## Stack & Approved Dependencies
- Language/runtime: Python 3.14 (`.python-version`, `pyproject.toml`).
- Package manager/build backend: `uv` with `uv.lock`; `uv_build`.
- Approved runtime dependencies: none (`dependencies = []`).
- Approved dev dependencies: `pytest`, `ruff` (`pyproject.toml` `[dependency-groups].dev`).
- Unlisted dependencies require human approval before adding or swapping.

## Repo Map
- Project & cockpit helpers: `src/ultimate_orchestrator/` (entry point `ultimate_orchestrator:main`), `src/safety.py`, `src/state_validator.py`.
- Tests: `tests/` (`tests/test_safety.py`, `tests/test_smoke.py`, `tests/test_state_validator.py`, `tests/test_verify_gate.py`).
- Orchestration & verification: `scripts/task.ps1`, `scripts/verify.py`, `justfile` (`task`, `verify`, `verify-all`, `init-handoff`).
- Docs & templates: `docs/adr/`, `.github/ISSUE_TEMPLATE/issue-spec.md`, `HANDOFF.example.md`, `prompts/gated-run.md`.

## Module / Layer Pattern
- Orchestration/I/O layer: `scripts/task.ps1` reads issue data, builds JSON for `src.safety`, manages worktrees, ports, `.env`, `.task-state.json`, and Herdr agent launch.
- Verification gate: `scripts/verify.py` inspects `git diff` vs `origin/main` and runs `ruff` + `pytest` (or skips on docs-only diffs; fails closed when `origin/main` is missing).
- Business logic: `src/safety.py` and `src/state_validator.py` keep pure validation separate from CLI I/O.

## Invariants & Deny Behavior
- Auto mode fails closed to Gated if issue lookup is skipped/fails, the classifier errors or returns empty/unparseable output, or returns any downgrade reason (`scripts/task.ps1`, `tests/test_safety.py`).
- OpenCode never runs Auto (`AGENTS.md`).
- Agents never approve each other's permission prompts; never push, force-push or delete branches without explicit human approval; agents never merge to `main`.
- Do not modify existing tests outside task scope without stopping and asking.

## Exact Commands
- **Setup:** `uv sync --locked`
- **Dev run:** `uv run ultimate-orchestrator`
- **Targeted test:** `uv run pytest tests/test_safety.py`
- **Full test suite:** `uv run pytest`
- **Verification gate (diff-aware):** `just verify` (runs `uv run python scripts/verify.py`)
- **Verification gate (all):** `just verify-all` (runs `uv run python scripts/verify.py all`)
- **Lint:** `uv run ruff check .`
- **Format:** `uv run ruff format --check .` (write: `uv run ruff format .`)
- **Build:** `uv build`
- **Safety CLI:** `uv run python -m src.safety` (JSON on stdin)
- **State validator CLI:** `uv run python -m src.state_validator <file>`
