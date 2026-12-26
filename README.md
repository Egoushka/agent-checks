<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/readme/banner-dark.svg">
  <img alt="agent-checks: Check only the lines a change adds for what coding agents get wrong, and fail with a message that tells the agent what to fix." src=".github/readme/banner-light.svg" width="100%">
</picture>

<p>
  <a href="https://github.com/Egoushka/agent-checks/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Egoushka/agent-checks/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="Licence: MIT" src="https://img.shields.io/badge/licence-MIT-5f5a51"></a>
</p>

Check only the lines a change adds for what coding agents get wrong, and fail with a message that tells the agent what to fix.

<!-- readme:status:start -->
**Active**. I work on it this month.
<!-- readme:status:end -->

Coding agents fail in a few repeatable ways: they skip the failing test, catch and drop the exception, silence the
warning, leave a `NotImplementedException`, or write a test that asserts nothing and call the task verified. Rules in a
prompt file are a hope. Geoffrey Huntley's idea, a hook that reads the diff and fails with a message addressed to the
agent, turns each rule into a mechanism: the agent reads the message and fixes the cause in the same loop. I wanted
that for every repo I own, fast enough to run on every edit, and strict only about lines the change adds, so old code
never blocks new work.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/readme/demo-dark.svg">
  <img alt="Terminal recording: agent-checks check --staged: two problems, then none" src=".github/readme/demo-light.svg">
</picture>

<sub>One real run of the quickstart commands, kept in <a href="docs/demo.md">docs/demo.md</a>: a skipped test and an empty catch fail with exit 1, then the fixed file passes.</sub>

## Quickstart

You need Python 3.11 or later and git; nothing else is installed by hand, because the checkers (ast-grep, typos, ruff)
ship as wheels with the package. This makes a throwaway repository, stages a file with two mistakes, watches the check
fail, then fixes the file and watches it pass.

```sh
git clone --depth 1 https://github.com/Egoushka/agent-checks
pip install --quiet ./agent-checks
agent-checks --version
git init -q -b main sample && cd sample
git config user.email you@example.com && git config user.name you
cat > sample.py <<'PY'
import pytest

@pytest.mark.skip
def test_add():
    assert 1 + 1 == 2

def load(path):
    try:
        return open(path).read()
    except Exception:
        pass
PY
git add sample.py
agent-checks check --staged || test $? -eq 1   # exits 1 and prints two problems
cat > sample.py <<'PY'
def test_add():
    assert 1 + 1 == 2

def load(path):
    with open(path) as f:
        return f.read()
PY
git add sample.py
agent-checks check --staged                    # exits 0
```

### Use it in your own repo

These steps install tools or run on GitHub, so CI does not prove them. Install from a tag and wire the hooks with
lefthook (`brew` is one way to get the tools; any package manager that has them works):

```text
uv tool install git+https://github.com/Egoushka/agent-checks@v1.0.0
brew install lefthook betterleaks zizmor    # commit-hook runner, secret scanner, workflow linter
cd your-repo && agent-checks install        # writes lefthook.yml and .agent-checks.toml, installs the hooks
agent-checks check                          # what you have staged, or the working tree against HEAD
```

`agent-checks doctor` prints one paste-able report (version, platform, which settings are set, which tools are found) for a bug
report. It redacts home paths, tokens and private addresses, shows setting names only, and sends nothing anywhere; it exits 1 when a
required tool is missing. Each release also attaches its wheel and `SHA256SUMS`, so `pip install` of that wheel works too.

In CI, on pull requests (check out at least two commits so the base is present):

```yaml
- uses: actions/checkout@v7
  with: { fetch-depth: 2 }
- uses: Egoushka/agent-checks@v1.0.0
```

The action installs the package from its own checkout into a virtualenv and runs `agent-checks check --base auto --format github`,
so findings show as annotations on the pull request ([action.yml](action.yml)). It has one input, `base`. To require
that a PR body carries Spec, Claim, Checks, Scope, Risk and Agent, and that the change stays inside Scope, add
`- uses: Egoushka/agent-checks/change-record@<tag>` to a job on `pull_request` (types `opened`, `edited`,
`synchronize`) and make it a required check ([docs/specs/change-record-rule.md](docs/specs/change-record-rule.md)).

For Claude Code, one `PostToolUse` hook on `Edit|Write|MultiEdit` that runs `agent-checks hook claude`. It does nothing
in repos without `.agent-checks.toml` (in the working tree or on the local `origin/main`, so a branch cut before the repo
opted in is still checked); where there is one, a problem in the lines just written comes back to the agent
before it moves on ([docs/guide/claude-code-hook.md](docs/guide/claude-code-hook.md)).

## What it does

- Checks only the lines a change adds: staged changes, a branch against its base, one commit, or one file
  right after an agent edits it.
- 37 rules in C#, Kotlin, Java, Python, TypeScript/JavaScript, Go, Compose files and shell: skipped, focused or
  tautological tests, tests without an assertion, fixed sleeps in tests, deleted tests and assertions,
  empty catches, `throw ex;`, `async void`, silenced warnings, weakened quality gates, stubs, TODOs
  without an issue, commented-out code, debugger leftovers, conflict markers, private keys, `.env` files,
  and, from my earlier standards repo: raw EF SQL built from strings, `new HttpClient()`,
  `DateTime.UtcNow`, sync-over-async, interpolated log templates, and Compose files that mount the
  Docker socket, run privileged or publish a port on every interface.
- Runs typos, ruff and shellcheck and keeps only what they report on added lines, so a repo can adopt them
  without fixing its history first.
- Every failure message is an instruction: what is wrong and what to do instead. A deliberate exception
  takes a marker with a reason, `agent-checks: allow <rule> -- <why>`, and the check reports it.
- One install per repo: `agent-checks install` writes `lefthook.yml` and `.agent-checks.toml`, and moves
  existing `.githooks` scripts under lefthook.

## What it does not do

- Formatting: each stack's formatter does it better.
- Full linting of old code: it reports only lines the change adds, so a repo can adopt it without fixing its history.
- Anything that needs a build: a check takes milliseconds to a few hundred milliseconds, so it cannot compile or run
  your tests. The one build-adjacent hook is `dotnet format whitespace` on pre-push, which the install writes for .NET repos.
- Stop a determined bypass: `--no-verify` or `LEFTHOOK=0` skip the hook, which is why the same check also runs in CI
  and the failure message tells the agent not to bypass it.

## How it works

```mermaid
flowchart LR
  A[Claude Code edit] -->|PostToolUse hook| E
  B[git commit] -->|lefthook pre-commit| E
  C[pull request] -->|GitHub Action| E
  D[orchestrator gate] -->|check --base| E
  E[agent-checks:<br/>lines the change adds] --> F{problem?}
  F -->|no| G[pass]
  F -->|yes| H[message to the agent:<br/>what is wrong, what to do]
  H --> A
```

`git diff -U0` gives the added lines per file. Content for the structural pass comes from where the
change lives: the index for a commit, the commit itself for `--commit`, the working tree otherwise, read
in one `git cat-file --batch` call, so partial staging never shifts a line number. Three passes run in
parallel: regex rules on the added lines, one `ast-grep` scan with the structural rules in
[`src/agent_checks/data/rules`](src/agent_checks/data/rules), and the linters. A finding counts only if
it touches an added line. Deleted tests and assertions are counted across the whole change, so a test
moved between files is not a deletion.

## Numbers

Measured on an M-series MacBook with the machine under load (load average 25), `agent-checks check
--commit` as a fresh process over each repo's last 20 commits, interpreter start included
(`agent-checks bench` reproduces the in-process part):

| Repo | Median added lines | p50 | p95 |
|---|---|---|---|
| [chargehand](https://github.com/Egoushka/chargehand) (C#, TS) | 77 | 193 ms | 349 ms |
| A C# service | 494 | 218 ms | 482 ms |
| An Android app (Kotlin) | 58 | 179 ms | 369 ms |
| A TypeScript site | 27 | 163 ms | 233 ms |
| An infrastructure repo (YAML, shell, Python) | 5 | 165 ms | 233 ms |

The Claude Code hook on a 405-line C# file with 10 added lines: 169 ms p50, 389 ms p95.

Calibration: over the last 40 commits of 11 of my own repos (about 360 commits, written by me and by agents),
the error rules fired 22 times: 13 fixed delays in tests, 6 suppressions without a reason, 1
`continue-on-error`, and one commit that deleted 7 tests. Before the calibration pass the same history gave
220 findings; the drop came from moving typos and whitespace to warnings, reading assertion helpers
(`shows(...)`, `EnsureParsed(...)`) as assertions, and counting moved tests as moves.

The nine rules ported from my earlier standards repo were replayed over the last 40 commits of four of those repos: 7 hits, all genuine uses of the flagged API (6 `DateTimeOffset.UtcNow`,
1 `new HttpClient` with a custom handler); an audit of every tracked line found one false hit (an `await`ed
`.Result`) and one comment naming `docker.sock`, both fixed. All but the two error-level Compose rules and
the raw-SQL rule start as `warn`.

## Docs

- [Guide](docs/guide/index.md): install, hooks, CI, configuration and troubleshooting.
- [docs/rules.md](docs/rules.md): every rule, its scope and whether a marker can allow it, plus the
  config file.
- [templates/](templates): copyable scaffolds that are not diff checks: NuGet and `Directory.Build.props`
  settings, a Stryker workflow, .NET test tooling (ArchUnitNET, Coyote, hurl, oasdiff) and Dependabot
  auto-merge.
- [docs/change-record-v0.1.md](docs/change-record-v0.1.md): the change-record format, an in-toto predicate that says
  what a change claims and which checks proved it, with its JSON Schema and `verify-record` (CC BY 4.0).
- [docs/specs/change-record-rule.md](docs/specs/change-record-rule.md): the `change-record` rule, the same six
  fields as plain lines in a PR body, and its action in [change-record/](change-record).
- [docs/beyond.md](docs/beyond.md): what else raises agent code quality (diff coverage, mutation testing
  on changed code, snapshots, property tests), ranked with a recommendation.

## Help and feedback

- **Something broke or surprised you:** [open an issue](https://github.com/Egoushka/agent-checks/issues/new/choose).
  Include `agent-checks --version`, the command you ran and the output; scrub hostnames and keys, the repository is public.
- **A security problem:** use the repository's [security policy](https://github.com/Egoushka/agent-checks/security/policy), not a public issue.
- **A rule that fired on code that was fine:** an issue with the line and the rule name helps most; `agent-checks rules` lists them.

## Licence

[MIT](LICENSE).

<!-- readme:footer:start -->
---

<sub>Made by [Yehor Hrabovskyi](https://hrabovskyi.online) · [MIT licence](LICENSE).</sub>
<!-- readme:footer:end -->
