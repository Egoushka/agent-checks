---
title: "Allow markers and scope"
description: "Let one flagged line through with a reason, allow a whole-change rule for one run, and pin the files a task may touch."
order: 5
section: "Guides"
---

A rule is sometimes right to fire and the line is still correct. You say so in the code, with a reason, and the check reports the exception instead of hiding it.

## Allow one line

Put a comment on the flagged line or the line above it:

```csharp
// agent-checks: allow suppress-warning -- the source generator needs instance methods
#pragma warning disable CA1822
```

The reason after `--` must be five characters or more. Without it the marker itself fails as `allow-without-reason`. The rules `focused-test`, `tautology`, `merge-conflict`, `private-key` and `plaintext-env` cannot be allowed. The `Allow marker` column in [docs/rules.md](../rules.md) says which rules take a marker.

A suppression that already carries its reason passes without a marker: biome's `biome-ignore rule: reason`, ESLint's `-- reason`, `SuppressMessage(..., Justification = "...")`, or a trailing comment of three or more words.

## Allow a whole-change rule for one run

Rules that look at the whole change (`deleted-tests`, `deleted-assertions`, `large-file` and others) have no line for a marker. Set `AGENT_CHECKS_ALLOW` to `<rule>: <reason>` pairs, separated by semicolons, for that run:

```bash
AGENT_CHECKS_ALLOW='deleted-tests: FooTests moved into BarTests in this change' git commit
```

Each entry needs a reason. The variable is read when the check starts, so it lasts only for the command you put it on.

## Pin the files a task may touch

An orchestrator that hands an agent one task can limit it to some paths. Every changed file outside the globs fails as `out-of-scope`:

```bash
AGENT_CHECKS_SCOPE='src/Billing/**,tests/Billing/**' agent-checks check --base origin/main
```

Or write one glob per line in `.git/agent-checks-scope`. The failure message says to revert the file, or to widen the scope and say why.

## Switch a rule off or change its level

For the whole repository, use `disable`, `warn`, `error` and `[rules.<id>] exclude` in `.agent-checks.toml` ([Configuration and commands](configuration.md#config-file)).

> [!WARNING]
> `disable` removes the rule for every file and every author, human or agent. Prefer a marker with a reason when one line is the exception.
