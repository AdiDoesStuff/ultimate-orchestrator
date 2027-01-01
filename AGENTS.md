# AGENTS.md - Repository Rules

## Read First
- `CONTEXT.md` for domain terms and invariants
- `docs/adr/` for design decisions
- The GitHub issue for goal, scope, mode and acceptance tests
- `HANDOFF.md`, if present, before resuming work

## Autonomy Modes
- **Guided:** human approves spec, plan, each milestone and merge.
- **Gated (default):** human approves spec and plan (together, before any edit) and merge.
- **Auto:** human approves spec and merge. Only in Antigravity CLI with its sandbox enabled. If you can't confirm the sandbox is on, use Gated. OpenCode never runs Auto.
- If the mode is missing or unclear, use Gated.

## Safety Downgrade
Never run in Auto if the task touches any of these (use Gated; Guided stays Guided):
- Authentication, sessions or cryptographic keys
- Secrets, credentials or environment variable schemas
- Persistent data deletion, schema drops or migrations
- Project dependencies
- CI/CD workflows or repository configuration

## Skills
Load the matching skill before editing or reviewing:
- Bug or failing check -> `@systematic-debugging`
- New behavior or bug fix -> `@test-driven-development`
- Before reporting done -> `@verification-before-completion`
- Handling review feedback -> `@receiving-code-review`
- Frontend or UI work -> `@impeccable`
- All code changes -> `@ponytail` (smallest change that fully solves it)

Rules:
- Pane 1 passes applicable `@skill-id` tags to Pane 2 in delegation prompts; Pane 2 loads them before editing or reviewing.
- Skills never override `AGENTS.md`, `just verify`, stop rules or reviewer read-only limits.
- If a tagged skill is missing, note it in `HANDOFF.md` and continue under `AGENTS.md` and `CONTEXT.md`. Pane 2 reports it to Pane 1 instead of editing `HANDOFF.md`.

## Delegation
- Only Pane 1 delegates. Pane 2 never delegates back.
- Delegate only separate, worthwhile, strictly bounded tasks.
- Every delegation states: goal, worktree directory, branch, allowed files, forbidden files, applicable `@skill-id` tags, verification command, and "do not commit, stash, checkout, reset or clean".
- Never approve the other agent's permission prompts or file changes.
- Target herdr agents by pane ID from `herdr agent list`, not by agent name.

## Reviewer
- Read-only. It comments and never edits. Enforce this in its tool permissions, not only in its prompt.
- It ends with one verdict:
  - `OK TO MERGE`: acceptance tests met, in scope, only minor findings.
  - `FIX FIRST`: fixable defects, missing tests or scope cleanup.
  - `BLOCK`: acceptance tests fail, a safety or scope rule is broken, or existing behavior breaks.

## Git and Verification
- No agent runs `git stash`, `reset`, `checkout` or `clean` without explicit human approval.
- Never push, force-push or delete branches without explicit human approval.
- Never merge to `main`.
- Ask before adding or swapping dependencies.
- Run `just verify` before committing or reporting a job complete.
- Update `HANDOFF.md` after every milestone and before halting. Only Pane 1 edits it.
- Do not guess commands (use `CONTEXT.md` section 7 or ask).

## Stop Rules (All Modes)
Halt if any of these happen:
1. The same check fails 3 times in a row.
2. An existing test must be modified, or an out-of-scope edit is needed.
3. The spec is ambiguous or contradicts the code or an ADR.
4. The quota or rate limit is reached.

When halting, do not force a commit, disable checks or rewrite test assertions.
Log to `HANDOFF.md` what was tried, the exact error, files modified and the decision needed, then tell the human. In Auto mode, also comment this on the issue.
