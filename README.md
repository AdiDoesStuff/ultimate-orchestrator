# ultimate-orchestrator

## Orchestration Workflow

Start a task from the repository root:

```sh
just task <id> <mode>
```

`<id>` is the GitHub issue number. `<mode>` is `guided`, `gated`, or `auto`; it defaults to `gated` when omitted.

### Autonomy Modes

| Mode | Human approval required |
| --- | --- |
| `guided` | Spec, plan, each milestone, and merge |
| `gated` | Spec, plan, and merge |
| `auto` | Spec and merge; must run in Antigravity CLI with its sandbox enabled (OpenCode never runs Auto) |

### Safety Downgrade

If `auto` is requested for an issue touching any of these areas, the effective mode is forced to `gated`:

- Authentication, sessions, or cryptographic keys
- Secrets, credentials, or environment variable schemas
- Persistent data deletion, schema drops, or migrations
- Project dependencies
- CI/CD workflows or repository configuration

done by Aditya Vineeth
