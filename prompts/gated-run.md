# Gated run: issue #{{ISSUE}}

You are the driver (Pane 1). OpenCode is in pane {{PANE2_ID}}. Follow AGENTS.md.

## 1. Plan, then stop
- Read the issue (`gh issue view {{ISSUE}}`), AGENTS.md, CONTEXT.md and relevant ADRs.
- Plan small tasks. For each: owner (you or OpenCode), files it may edit, check command.
- No file may have two owners at the same time.
- Show the plan and WAIT for my approval. Edit nothing before that.

## 2. Build
- Delegate to OpenCode whenever a task is separable (own files, clear check). Size doesn't matter.
- Every delegation states: goal, worktree path, branch, allowed files, forbidden files, targeted check, "do not commit, stash, checkout or reset".
- Do NOT sit idle waiting on OpenCode. After dispatching a task (non-blocking), continue working on your own tasks in parallel as long as your files do not overlap with OpenCode's allowed files.
- While both of you are editing, run only targeted checks on your own files.
- Only wait for OpenCode once you have no remaining independent tasks (or need its output to continue). When it reports, don't review its code yet—just confirm with `git status` that it stayed in its files.
- Never approve OpenCode's permission prompts. If it is blocked on one, tell me.
- If OpenCode is unavailable or out of quota, do the task yourself.

## 3. Verify
- When all tasks are done, run `just verify` on the combined result. It must pass before review.

## 4. Review (read-only)
- Run `git add -N .` so new files show up in diffs, then get the base: `git merge-base origin/main HEAD`.
- Run `git status --porcelain` and `git diff | git hash-object --stdin` and keep both results.
- Send OpenCode (pane {{PANE2_ID}}) this, with the blanks filled in. You can't spawn the subagent yourself. Use the OpenCode session already running; do not start or restart one:
  "Use the reviewer subagent. Pass it this task unchanged and return its full output without editing or acting on it:
  Review the uncommitted work in <worktree path>. Use `git diff <base SHA>` and `git status`, not `main...<branch>`.
  Goal: <from issue>. Acceptance tests: <from issue>. Out of scope: <from issue>. `just verify`: <result>."
- Run the two commands again. If either result changed, stop and tell me.
- On BLOCK or FIX FIRST: fix, run `just verify`, request a new review. Max 2 reviews in total, then stop and report.
- On OK TO MERGE: carry any MINOR findings into the hand-back.
- If OpenCode or the subagent is unavailable, stop and tell me. Never review your own work in its place.

## 5. Hand back
Do not commit, push or open the PR. Update HANDOFF.md, then give me:
1. What changed, the `just verify` result, the reviewer verdict and any open findings.
2. Exact commands: stage named files, commit, fetch, rebase on origin/main, `just verify`, push, `gh pr create`, `gh pr checks --watch`. If the branch was already pushed, use `--force-with-lease` after the rebase.
3. Draft PR title and body, including `Closes #{{ISSUE}}`.

## Stop and ask me if
- the same check fails 3 times
- the spec is ambiguous or contradicts the code
- you need to edit an out-of-scope file or an existing test