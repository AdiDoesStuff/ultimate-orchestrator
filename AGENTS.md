# AGENTS.md - Repository Rules

## Read First
- `CONTEXT.md` for domain terms and invariants
- `docs/adr/` for design decisions
- The GitHub issue for goal, scope, mode and acceptance tests
- `HANDOFF.md`, if present, before resuming work

## Autonomy Modes
- **Guided:** human approves spec, plan, each milestone and merge.
- **Gated (default):** human approves spec, plan and merge.
- **Auto:** human approves spec and merge. Only in Antigravity CLI with its sandbox enabled. OpenCode never runs Auto.
- If the mode is missing or unclear, use Gated.

## Safety Downgrade
Use Gated if the task touches any of these:
- Authentication, sessions or cryptographic keys
- Secrets, credentials or environment variable schemas
- Persistent data deletion, schema drops or migrations
- Project dependencies
- CI/CD workflows or repository configuration
- Ask before adding or swapping dependencies.

## Skills
Load the matching skill before editing or reviewing:
- Bug or failing check -> `@systematic-debugging`
- New behavior or bug fix -> `@test-driven-development`
- Before reporting done -> `@verification-before-completion`
- Handling Stage 5 review feedback -> `@receiving-code-review`
- Frontend or UI work -> `@impeccable`
- All code changes -> `@ponytail` (smallest change that fully solves it)

Rules:
- Pane 1 passes applicable `@skill-id` tags to Pane 2 in delegation prompts; Pane 2 loads them before editing or reviewing.
- Skills never override `AGENTS.md`, `just verify`, stop rules, or reviewer read-only limits.
- If a tagged skill is missing, note it in `HANDOFF.md` and continue under `AGENTS.md` and `CONTEXT.md`.

## Delegation
- Only Pane 1 delegates. Pane 2 never delegates back.
- Delegate only separate, worthwhile, strictly bounded tasks.
- Every delegation states: goal, worktree directory, branch, files not to touch, applicable `@skill-id` tags, and verification command.
- Never approve the other agent's permission prompts or file changes.
- Target herdr agents by pane ID from `herdr agent list`, not by agent name.
- The reviewer is read-only. It comments and never edits.

## Git and Verification
- Never push, force-push or delete branches without explicit human approval.
- Never merge to `main`.
- Run `just verify` before committing or reporting a job complete.
- Update `HANDOFF.md` after every milestone and before halting.
- Do not guess commands (use CONTEXT.md or ask).

## Stop Rules (Auto Mode)
Halt if any of these happen:
1. The same check fails 3 times in a row.
2. An existing test must be modified, or an out-of-scope edit is needed.
3. The spec is ambiguous or contradicts the code or an ADR.
4. The time or quota cap is reached.

When halting, do not force a commit, disable checks or rewrite test assertions.
Log to `HANDOFF.md` and comment on the issue with: what was tried, the exact error, files modified, and the decision needed.