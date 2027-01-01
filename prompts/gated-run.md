# Gated run: issue #{{ISSUE}}

You are the driver (Pane 1). OpenCode is in pane {{PANE2_ID}}. Follow `AGENTS.md` for delegation, skills, git safety and stop rules.

## 1. Plan, then stop
- Run `git fetch origin`.
- Read the issue (`gh issue view {{ISSUE}}`), `AGENTS.md`, `CONTEXT.md` and relevant ADRs.
- Plan small tasks. For each: owner (you or OpenCode), allowed files, `@skill-id` tags and check command.
- No file may have two owners at the same time. Only you edit `HANDOFF.md`.
- Show the spec summary and task plan together and WAIT for my approval. Edit nothing before that.

## 2. Build
- Delegate as defined in `AGENTS.md`, without blocking:
  `herdr agent prompt {{PANE2_ID}} "<delegation prompt>"`
- Keep working on your own tasks while OpenCode works. Do not sit idle.
- While both of you are editing:
  - Run only targeted checks on your own files.
  - Run no repo-wide formatters, codegen or lockfile updates.
  - Failures caused by the other agent's half-written files do not count toward the 3-failure limit.
- When you have no independent work left, or need OpenCode's output:
  `herdr agent wait {{PANE2_ID}} --timeout 600000`
  `herdr agent read {{PANE2_ID}} --source recent-unwrapped --lines 120`
- If the wait times out or shows `blocked`, read the pane before doing anything. Do not resend the task blindly.
- Never approve OpenCode's permission prompts. If it is blocked on one, tell me.
- When OpenCode reports, don't review its code yet. Check with `git status` that only planned files changed.
- If OpenCode is unavailable or out of quota, check for partial edits, then do the task yourself.

## 3. Verify
- When all tasks are done, run `just verify` on the combined result. It must pass before review.

## 4. Review (read-only)
1. Run `git ls-files --others --exclude-standard`. If any file is not part of this task, stop and ask me.
2. Run `git add -N .` so new task files appear in the diff.
3. Write the review request to `.agent-tmp/review-{{ISSUE}}.md` (must be gitignored):
   - Worktree path
   - "Review with `git status` and `git diff $(git merge-base origin/main HEAD)`. This covers commits on the branch and uncommitted changes."
   - Goal, acceptance tests and out of scope, from the issue
   - `just verify` result
   - "End with one verdict line: OK TO MERGE, FIX FIRST or BLOCK."
4. Take a snapshot and keep both results:
   `git status --porcelain`
   `git diff $(git merge-base origin/main HEAD) | git hash-object --stdin`
5. Send it to the running OpenCode session. Do not start or restart one:
   `herdr agent prompt {{PANE2_ID}} "Use the reviewer subagent. Pass it the contents of .agent-tmp/review-{{ISSUE}}.md unchanged and return its full output without editing or acting on it." --wait --timeout 900000`
   `herdr agent read {{PANE2_ID}} --source recent-unwrapped --lines 200`
6. Run the snapshot commands again. If either result changed, stop and tell me.

- No complete output or no verdict line: stop and tell me.
- `BLOCK` or `FIX FIRST`: fix, run `just verify`, request a new review. Max 2 reviews in total, then stop and report.
- `OK TO MERGE`: carry any minor findings into the hand-back.
- If OpenCode or the reviewer is unavailable, stop and tell me. Never review your own work in its place.

## 5. Hand back
Do not commit, push or open the PR. Update `HANDOFF.md`, then give me:
1. What changed, the `just verify` result, the reviewer verdict and any open findings.
2. Exact commands: stage named files, commit, `git fetch origin`, `git rebase origin/main`, `just verify`, push, `gh pr create`, `gh pr checks --watch`. If the branch was already pushed, use `--force-with-lease`.
3. Draft PR title and body, including `Closes #{{ISSUE}}`.

State this with the commands: if the rebase conflicts, stop. Resolve, run `just verify` and get a new review before pushing.
