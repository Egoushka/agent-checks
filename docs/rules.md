# Rules and configuration

Generated from `agent-checks rules --markdown`; the messages themselves live in
[`src/agent_checks/rules.py`](../src/agent_checks/rules.py).

Every rule looks only at lines the change adds, except the whole-change rules (deleted tests and
assertions, file size, `.env`, scope), which look at the change as a whole. `error` rules fail the check;
`warn` rules are printed and never fail it.

| Rule | Catches | Scope | Allow marker | Level |
|---|---|---|---|---|
| `skip-test` | A test is skipped, ignored or disabled. | added lines | yes | error |
| `focused-test` | A test is focused with .only, which silently skips every other test. | added lines | no | error |
| `tautology` | An assertion that can never fail. | added lines | no | error |
| `test-without-assert` | A new test that never asserts. | added lines | yes | error |
| `sleep-in-test` | A fixed sleep in a test. | test files | yes | warn |
| `live-network-in-test` | A test calls a live host. | test files | yes | warn |
| `repo-scan-in-test` | A test walks the whole repository. | test files | yes | warn |
| `source-text-in-test` | A test only checks that a source file contains certain text. | test files | yes | error or warn |
| `system-start-in-test` | A test builds or starts a whole system. | test files | yes | warn |
| `program-for-function` | A test starts an interpreter on a script to check it. | test files | yes | warn |
| `deleted-assertions` | The change removes more assertions from a test file than it adds. | test files | yes | error |
| `deleted-tests` | The change removes test cases. | test files | yes | error |
| `empty-catch` | An exception is caught and dropped. | added lines | yes | error |
| `bare-except` | A bare `except:` that also catches KeyboardInterrupt and SystemExit. | added lines | yes | error |
| `rethrow-loses-stack` | `throw ex;` resets the stack trace. | added lines | yes | error |
| `async-void` | An `async void` method outside an event handler. | added lines | yes | error |
| `suppress-warning` | A compiler, analyzer or linter warning is silenced. | added lines | yes | error |
| `weakened-gate` | A quality gate is turned down: warnings allowed, strict mode off, failures ignored, NuGet audit or locked restore off. | added lines | yes | error |
| `stub` | Unfinished code: a not-implemented stub. | added lines | yes | error |
| `todo-comment` | A TODO/FIXME without an issue reference. | added lines | yes | error |
| `commented-out-code` | Code left in a comment. | added lines | yes | error |
| `debug-leftover` | A debugger statement or breakpoint left in. | added lines | yes | error |
| `ef-raw-sql-concat` | SQL built by concatenation or string.Format and passed to a raw-SQL EF Core call. | added lines | yes | error |
| `new-httpclient` | `new HttpClient()` in application code. | added lines, not tests | yes | warn |
| `banned-time-api` | DateTime.Now/UtcNow or DateTimeOffset.Now/UtcNow in application code. | added lines, not tests | yes | warn |
| `sync-over-async` | Blocking on a task with .Result, .Wait() or GetAwaiter().GetResult(). | added lines, not tests | yes | warn |
| `gc-collect` | A forced garbage collection. | added lines, not tests | yes | warn |
| `log-interpolation` | An interpolated string used as a log message template. | added lines, not tests | yes | warn |
| `compose-docker-socket-mount` | A Compose service mounts the Docker socket. | added lines, Compose files | yes | error |
| `compose-privileged` | A Compose service runs privileged. | added lines, Compose files | yes | error |
| `compose-port-on-all-interfaces` | A Compose service publishes a port on every interface. | added lines, Compose files | yes | warn |
| `merge-conflict` | A merge conflict marker. | added lines | no | error |
| `private-key` | A private key in the change. | added lines | no | error |
| `trailing-whitespace` | Trailing whitespace. | added lines | yes | warn |
| `final-newline` | A file without a final newline. | whole change | yes | warn |
| `large-file` | A large file is added. | whole change | yes | error |
| `plaintext-env` | A plaintext .env file is committed. | whole change | no | error |
| `out-of-scope` | A changed file outside the task's declared scope. | whole change | yes | error |
| `typo` | A misspelled word (comments and docs only). | added lines | yes | warn |
| `ruff` | A ruff finding on an added line (the repo's ruff config, or ruff's defaults). | added lines | yes | error |
| `shellcheck` | A shellcheck warning or error on an added line. | added lines | yes | error |
| `allow-without-reason` | An agent-checks allow marker without a reason. | whole change | no | error |

`source-text-in-test` refuses only when it can show all three: the read names a source file of this repo (not a temp, output, fixture or golden place), the text is asserted on, and the test neither runs, imports nor calls into that file. Otherwise it warns. A shell search for a value made at run time (`grep -q "$name" file`) also only warns: it checks one place against another.

## The allow marker

When a flagged line is right, say why in a comment on that line or the one above:

```csharp
// agent-checks: allow suppress-warning -- the source generator needs instance methods
#pragma warning disable CA1822
```

The reason must be there (five characters or more), or the marker itself fails as `allow-without-reason`.
`focused-test`, `tautology`, `merge-conflict`, `private-key` and `plaintext-env` cannot be allowed. A
suppression that already carries its reason passes without a marker: biome's `biome-ignore rule: reason`,
ESLint's `-- reason`, `SuppressMessage(..., Justification = "...")`, or a trailing comment of three or more
words.

Whole-change rules have no line to put a marker on. Allow them for one run with an environment variable
that carries the reason:

```bash
AGENT_CHECKS_ALLOW='deleted-tests: FooTests moved into BarTests in this change' git commit
```

## Scope

An orchestrator can pin the files a task may touch. Every changed file outside the globs fails as
`out-of-scope`:

```bash
AGENT_CHECKS_SCOPE='src/Billing/**,tests/Billing/**' agent-checks check --base origin/main
```

or one glob per line in `.git/agent-checks-scope`.

## `.agent-checks.toml`

Its presence also turns on the Claude Code hook for the repo. A working tree without it uses the one on the local
`origin/main` ref, if that has it (hook only; no fetch).

```toml
disable = ["todo-comment"]          # rule ids switched off
exclude = ["website/site/**"]       # never checked, on top of lockfiles, generated and vendored code
tests = ["**/selftest.sh"]          # extra test-file globs for the test-only rules
error = ["final-newline"]           # promote warnings to errors
warn = ["debug-leftover"]           # or demote errors to warnings
linters = ["typos", "ruff", "shellcheck"]
assert_helpers = ["shows", "golden"] # shared test helpers that assert, defined outside the test file
max_file_kb = 512

[rules.commented-out-code]
exclude = ["docs/examples/**"]
```

ruff uses the repo's own config when it has one (`ruff.toml`, `.ruff.toml` or `[tool.ruff]` in
`pyproject.toml`); otherwise a bug-only set: `E9,F,B006,B008,B012,B015,B017,B018,B023,B904,PLE`. typos
checks comments in code and all text in docs, because identifiers and string data produce mostly false hits.

## Commands

| Command | Use |
|---|---|
| `agent-checks check [--staged \| --base REF \| --commit SHA \| --all] [paths]` | the check; `--base auto` picks the PR base in GitHub Actions |
| `agent-checks check --format json\|github` | machine output, or GitHub annotations |
| `AGENT_CHECKS_BASE=<sha> agent-checks check` | same as `--base <sha>` when no mode flag is given; for orchestrators that run argv without a shell |
| `agent-checks change-record [--body FILE] [--base REF]` | the PR body carries Spec, Claim, Checks, Scope, Risk and Agent, and every changed file is in Scope ([spec](specs/change-record-rule.md)) |
| `agent-checks hook claude` | Claude Code PostToolUse hook; exit 2 hands the message to the agent; a test smell that only warns goes back as context |
| `agent-checks install [DIR]` | lefthook.yml + .agent-checks.toml, existing `.githooks` scripts moved under lefthook |
| `agent-checks bench -C DIR -n 20` | time the check over a repo's last commits |
| `agent-checks candidates RULE_DIR DIR... [-n 40] [--format json]` | replay candidate ast-grep rules (shaped like `src/agent_checks/data/rules`) over each repo's last N non-merge commits; a rule that fires on an already-accepted commit is a false positive and stays hand-written; exit 0 only if every candidate has zero |
| `agent-checks count DIR... [--out FILE]` | `{"findings": n, "asOf": "<ISO 8601>"}`: error findings over every tracked line of each repo, summed, no repo or file names. A nightly job runs it and a status page reads the file; `--out` writes atomically; an unreadable repo fails the run (exit 3) rather than lowering the count |
| `agent-checks doctor` | which engines are installed |

Exit codes: 0 clean, 1 findings, 3 a usage or git error, 4 a tool did not run.

Each outside tool (ast-grep, typos, ruff, shellcheck) has a time limit: 60 s per run, 7 s under the edit hook,
which Claude Code itself stops at 10 s. A tool past its limit is killed and reported as `NOT RUN`; the check
then never prints `ok` and `--format json` answers `"ok": false` with the tool under `not_run`.
