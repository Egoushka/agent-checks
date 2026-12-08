---
title: "Configuration and commands"
description: "Every agent-checks command, flag, environment variable, config key and exit code."
order: 7
section: "Reference"
---

The rules themselves, with their scope and level, are listed in [docs/rules.md](../rules.md). `agent-checks rules` prints the same ids and summaries.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | clean (or, for `hook`, nothing to report) |
| 1 | findings; for `install`, lefthook is missing or failed; for `doctor`, a required tool is missing |
| 2 | `hook claude` only: findings, with the message on stderr for the agent |
| 3 | a usage or git error, such as running outside a git repository |

## Commands

| Command | Use |
|---|---|
| `check` | check the lines a change adds |
| `diffcover` | share of added executable lines that tests run |
| `change-record` | check a PR body for Spec, Claim, Checks, Scope, Risk, Agent |
| `verify-record FILE` | check a JSON change record |
| `hook claude` | the Claude Code `PostToolUse` hook |
| `install [DIR]` | write `lefthook.yml` and `.agent-checks.toml` |
| `rules [--markdown]` | list every rule |
| `bench [-C DIR] [-n N]` | time the check over a repo's last N non-merge commits |
| `count DIR...` | count error findings over every tracked line |
| `candidates RULE_DIR DIR...` | replay candidate ast-grep rules over history |
| `doctor` | show which engines are installed |
| `--version` | print the version |

### agent-checks check

What the change is, by flag. With none, the staged changes if there are any, otherwise the working tree against `HEAD`.

| Option | Meaning |
|---|---|
| `--staged` | the index (pre-commit) |
| `--base REF` | the working tree against `merge-base(REF, HEAD)`. `auto` picks the PR base in CI. Default: `$AGENT_CHECKS_BASE` when set |
| `--commit SHA` | what one commit adds |
| `--all` | every line of every tracked file; an audit, not a gate |
| `-C DIR` | run in this directory |
| `--format text\|json\|github` | text for people, JSON for tools, `github` for annotations |
| `--timing` | print timings to stderr |
| `paths...` | limit the check to these paths |

`--base auto` resolves in this order: the first parent (`HEAD^1`) on a GitHub `pull_request` merge commit; `origin/$GITHUB_BASE_REF` when that is set; the remote's default branch (`refs/remotes/origin/HEAD`); then `HEAD~1`.

### agent-checks diffcover

| Option | Default | Meaning |
|---|---|---|
| `--coverage FILE` | `coverage.xml` | Cobertura XML written by your test run |
| `--base REF` | `$AGENT_CHECKS_BASE`, else `HEAD` | diff against `merge-base(REF, HEAD)` |
| `--fail-under PERCENT` | 80 | exit 1 below this share |
| `--report-only` | off | print, always exit 0 |
| `--format text\|github` | `text` | `github` prints annotations |
| `-C DIR` | current directory | run in this directory |

### agent-checks change-record

| Option | Meaning |
|---|---|
| `--body FILE` | the PR body as a file; `-` reads stdin. Default: the `pull_request` body in `$GITHUB_EVENT_PATH` |
| `--base REF` | also check changed files against Scope, diffing `merge-base(REF, HEAD)`; `auto` picks the PR base. Without it, Scope is not checked |
| `--format text\|github` | output format |
| `-C DIR` | run in this directory |

### agent-checks install

| Option | Meaning |
|---|---|
| `DIR` | the repository (default: the current directory) |
| `--dry-run` | print the plan and the `lefthook.yml` it would write; change nothing |
| `--force` | overwrite an existing `lefthook.yml` |
| `--files-only` | write the files, leave git hooks and `core.hooksPath` alone; activate after the PR merges |

It writes `.agent-checks.toml` and `lefthook.yml` if they do not exist. When `origin` is on github.com and `.github/workflows/agent-checks.yml` does not exist, it writes that workflow. When the repo has workflows and no `.github/zizmor.yml`, it writes one that pins third-party actions to a SHA. An existing `core.hooksPath` is unset and its `pre-commit`, `commit-msg` and `pre-push` scripts are called from lefthook. A .NET repo gets a `dotnet format whitespace` pre-push job. If `lefthook.yml` exists without an agent-checks job, it prints the job to add and does not overwrite the file.

### Other commands

| Command | Options |
|---|---|
| `bench` | `-C DIR`, `-n N` |
| `count DIR...` | `--out FILE` writes `{"findings": n, "asOf": "<ISO 8601>"}` atomically instead of printing it. An unreadable repo fails the run (exit 3) so the count is never too low |
| `candidates RULE_DIR DIR...` | `-n N` non-merge commits per repo (default 40), `--format text\|json`. Exit 0 only if no candidate fires on already-accepted history |
| `rules` | `--markdown` prints the rules table |

## Environment variables

| Variable | Used by | Meaning |
|---|---|---|
| `AGENT_CHECKS_BASE` | `check`, `diffcover` | the base ref when no mode flag is given; for tools that run argv without a shell |
| `AGENT_CHECKS_ALLOW` | `check` | `<rule>: <reason>` pairs separated by `;` or newlines; allows whole-change rules for one run. A reason under five characters is ignored |
| `AGENT_CHECKS_SCOPE` | `check` | comma or newline separated globs the change may touch. Otherwise `.git/agent-checks-scope`, one glob per line, `#` for comments |
| `GITHUB_EVENT_NAME`, `GITHUB_BASE_REF`, `GITHUB_EVENT_PATH` | `--base auto`, `change-record` | set by GitHub Actions; you do not set them |

## Config file

Put it at the repository root. Its presence turns on the Claude Code hook. Every key is optional.

| Key | Type | Default | Meaning |
|---|---|---|---|
| `disable` | list of rule ids | `[]` | rules switched off |
| `exclude` | list of globs | `[]` | never checked, on top of the built-in list |
| `tests` | list of globs | `[]` | extra test-file globs for the test-only rules |
| `error` | list of rule ids | `[]` | promote these to errors |
| `warn` | list of rule ids | `[]` | demote these to warnings |
| `linters` | list | `["typos", "ruff", "shellcheck"]` | linters whose output is filtered to added lines |
| `assert_helpers` | list of names | `[]` | shared test helpers that assert, defined outside the test file |
| `max_file_kb` | integer | 512 | the `large-file` limit |
| `[rules.<id>] exclude` | list of globs | none | skip one rule on these paths |

```toml title=".agent-checks.toml"
disable = ["todo-comment"]
exclude = ["website/site/**"]
tests = ["**/selftest.sh"]
error = ["final-newline"]
warn = ["sleep-in-test"]
assert_helpers = ["shows", "golden"]
max_file_kb = 512

[rules.commented-out-code]
exclude = ["docs/examples/**"]
```

A rule id that does not exist in `disable`, `warn`, `error` or `[rules.<id>]` is an error.

The built-in exclude list covers `node_modules`, `obj`, `dist`, `vendor`, `.venv` and `generated` directories, `*.g.cs`, `*.Designer.cs`, `Migrations/*.cs`, minified files, source maps and lock files. The full lists are `DEFAULT_EXCLUDE` and `DEFAULT_TESTS` in [engine.py](../../src/agent_checks/engine.py).

ruff uses the repository's own config (`ruff.toml`, `.ruff.toml` or `[tool.ruff]` in `pyproject.toml`) when it has one; otherwise a bug-only set: `E9,F,B006,B008,B012,B015,B017,B018,B023,B904,PLE`. typos checks comments in code and all text in docs, because identifiers and string data produce mostly false hits.
