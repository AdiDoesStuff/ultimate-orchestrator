---
name: Issue Spec
about: Standard task specification for the Dual-Agent Cockpit
title: ''
labels: ''
assignees: ''
---

### Autonomy Mode (tick exactly one, otherwise Gated)
- [ ] Guided (approve spec, plan, each milestone, merge)
- [ ] Gated (approve spec, plan, merge) [DEFAULT]
- [ ] Auto (approve spec, merge; sandboxed)

### Safety Downgrade Check
Ticking any of these forces Gated:
- [ ] Touches auth, sessions or cryptographic keys
- [ ] Touches secrets, env variable schemas or API credentials
- [ ] Deletes persistent data, drops schemas or runs migrations
- [ ] Adds or updates dependencies
- [ ] Modifies CI/CD workflows or repository configuration

### Goal
_1-3 sentences: desired outcome and context_

### Context and References
- Project context: `CONTEXT.md`
- Relevant ADRs: `docs/adr/...`
- Key source files: `...`

### Out of Scope (Strict)
- _Forbidden files, features or refactors_
- Do NOT modify existing tests outside this feature

### Acceptance Tests
- [ ] Test 1: _exact expected behavior_
- [ ] Test 2: _edge case or error handling_

### Verification Commands
- Targeted check: `...`
- Full suite: `just verify`

### Stop-Rule Budget
- Max consecutive failures: 3
- Time budget: 30 minutes