# Implementer registry

Which AI does the work on an issue. `triage` and `ship-issues` read this file. It is
separate from [roster.md](./roster.md), which lists the agent roles.

An issue can name one with an `**Implementer:**` line. With no line, the default is
used.

## claude-native

- **Default:** yes
- **Engine:** `native` (Claude Code's own agents)
- **Default model:** `inherit` (the same model as the session that started the run)
- **Default reasoning effort:** none
- **TDD strategy:** `specialist-red-green` (the agent writes the failing test, then
  the code that passes it)

## Model tiers (native-only)

An issue can ask for a different Claude model by adding a tier, such as
`**Implementer:** claude-native (fast)`. With no tier, the model stays at `inherit`.

| Tier       | Model enum |
| ---------- | ---------- |
| `flagship` | `fable`    |
| `balanced` | `sonnet`   |
| `fast`     | `haiku`    |
