<picture>
  <source media="(max-width: 600px)" srcset=".github/readme/welcome-phone.svg">
  <img alt="agent-checks: a school exercise book in which red pen marks a skipped test and a swallowed error. Only the lines added today are marked." src=".github/readme/welcome.svg" width="100%">
</picture>

<p>
  <a href="https://github.com/Egoushka/agent-checks/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Egoushka/agent-checks/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="Licence: MIT" src="https://img.shields.io/badge/licence-MIT-5f5a51"></a>
</p>

Check only the lines a coding agent just added for the shortcuts agents take, and tell it what to fix.

Coding agents fail in a few repeatable ways: they skip the failing test, catch and drop the exception, silence the
warning, leave a `NotImplementedException`, or write a test that asserts nothing, and then report the task done. A rule
in a prompt file does not stop them. A check that reads the diff and answers the agent does (Geoffrey Huntley's idea of
a hook that fails with a message addressed to the agent). agent-checks looks only at the lines a change adds, so old
code never blocks new work.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/readme/demo-dark.svg">
  <img alt="Terminal recording: agent-checks check --staged: two problems, then none" src=".github/readme/demo-light.svg">
</picture>

<sub>One real run of the quickstart commands, kept in <a href="docs/demo.md">docs/demo.md</a>: a skipped test and an empty catch fail with exit 1, then the fixed file passes.</sub>

## Where it catches an agent

- **While it is still editing.** As a Claude Code hook it checks the file just written and exits 2 with the message, so
  the agent reads what to fix before its next step ([hook setup](docs/guide/claude-code-hook.md)).
- **When it touches files nobody asked for.** `agent-checks change-record` fails a pull request whose body lacks six
  labelled lines (Spec, Claim, Checks, Scope, Risk, Agent) or whose change leaves the declared Scope. A reviewer reads
  what the change claims and what proved it without reading the agent's prose
  ([the rule](docs/specs/change-record-rule.md)).
- **At commit and pull request, on a repository full of old problems.** `agent-checks install` writes the git hooks, and
  the GitHub Action marks findings on the pull request. Only added lines and deleted tests count, so there is nothing to
  clean up first.
- **When new code has no test.** `agent-checks diffcover --base main` reads the Cobertura XML your test run writes and
  names the added lines that no test ran: `75% of 4 added executable lines are run by tests (need 80%)` ...
  `app/cart.py:7`.
- **Before a new rule can block anyone.** `agent-checks candidates <rule-dir> <repo>` replays your ast-grep rule over
  commits you already accepted. A rule that fires on them is reported as a false positive, with the lines.
- **Inside your own gate or dashboard.** `--format json` returns `ok`, `findings`, `warnings` and the exceptions that
  were allowed; `--commit` and `--all` audit what is already there; `count` totals open findings across repositories
  without naming them.

## One agent task, checked twice

A repository with `app/cart.py`, on a branch for one task. This is the setup:

```bash
git init -q -b main shop && cd shop
git config user.email you@example.com && git config user.name you
mkdir app
printf 'def total(prices):\n    return sum(prices)\n' > app/cart.py
touch .agent-checks.toml                  # opts this repository into the hook
git add -A && git commit -qm start
git switch -qc task
```

The agent "handles errors". The hook receives the same JSON that Claude Code sends:

```bash
cat > app/cart.py <<'PY'
import logging


def total(prices):
    try:
        return sum(prices)
    except Exception:
        pass
PY
echo "{\"tool_input\":{\"file_path\":\"$PWD/app/cart.py\"}}" | agent-checks hook claude
echo "exit $?"
```

```text
agent-checks found problems in lines you just wrote in app/cart.py. Fix them now, before moving on.

ruff: ruff reports a problem in a line you added. Fix it; `ruff rule <code>` explains each code.
  app/cart.py:1  F401 `logging` imported but unused  | import logging
  ...
empty-catch: This catch block swallows the exception, so the failure disappears without a trace. Handle it, log it with context and rethrow, or narrow the catch to the exception you expect. If dropping it is right, say why in a comment inside the block.
  app/cart.py:7  | except Exception:
  ...
exit 2
```

Sometimes dropping an error is the right call. The exception then needs a reason in the code, and the check reports it:

```bash
cat > app/cart.py <<'PY'
def total(prices):
    try:
        return sum(prices)
    # agent-checks: allow empty-catch -- a price feed gap must not stop checkout
    except Exception:
        pass
PY
git add -A && agent-checks check --staged
git commit -qm "guard total"
```

```text
agent-checks: ok (1 files, 5 added lines, 1 allowed by marker)
```

Next the agent also changes a setting nobody asked about. The task's pull request declared its scope:

```bash
printf 'DEBUG = True\n' > app/settings.py
git add -A && git commit -qm settings
cat > ../body.md <<'MD'
Spec: https://github.com/you/shop/issues/7
Claim: you/shop#7
Checks: tests/test_cart.py pass run 41
Scope: app/cart.py tests/**
Risk: none
Agent: run-41, a-model, $0.20
MD
agent-checks change-record --base main --body ../body.md
```

```text
agent-checks change-record: 1 problem in the PR body:
  app/settings.py: changed, but outside Scope. Revert the change to this file, or if the task needs it, add it to Scope and say why.
Edit the PR description to fix each one; do not drop a field to get past the rule.
```

## Quickstart

You need Python 3.11 or later and git. The checkers (ast-grep, typos, ruff) come with the package.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install --quiet git+https://github.com/Egoushka/agent-checks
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

## Use it in your own repository

Install a release, then wire the git hooks. The hooks need [lefthook](https://lefthook.dev) to run and
[betterleaks](https://github.com/betterleaks/betterleaks), the secret scanner the written `lefthook.yml` calls: without
it every commit fails (or delete that job). `zizmor` lints workflows where a repository has them.

```bash
uv tool install git+https://github.com/Egoushka/agent-checks@v1.1.3
cd your-repo
agent-checks install        # writes lefthook.yml and .agent-checks.toml, installs the hooks
agent-checks check          # what you have staged, or the working tree against HEAD
```

`agent-checks doctor` prints one report to paste into a bug: version, platform and which tools it found. It redacts home
paths, tokens and private addresses and sends nothing anywhere. Each release also attaches its wheel and `SHA256SUMS`.

In CI, on pull requests (check out two commits so the base is present):

```yaml
- uses: actions/checkout@v7
  with: { fetch-depth: 2 }
- uses: Egoushka/agent-checks@v1.1.3
```

The action has one input, `base` ([action.yml](action.yml)). To require the six lines and the scope, add
`- uses: Egoushka/agent-checks/change-record@v1.1.3` to a job on `pull_request` (types `opened`, `edited`,
`synchronize`) and make it a required check.

## What it does

- Checks only the lines a change adds: staged changes, a branch against its base, one commit, or one file
  right after an agent edits it.
- Rules for C#, Kotlin, Java, Python, TypeScript/JavaScript, Go, Compose files and shell: skipped, focused or
  tautological tests, tests without an assertion, fixed sleeps in tests, deleted tests and assertions,
  empty catches, `throw ex;`, `async void`, silenced warnings, weakened quality gates, stubs, TODOs
  without an issue, commented-out code, debugger leftovers, conflict markers, private keys, `.env` files,
  raw EF SQL built from strings, `new HttpClient()`, `DateTime.UtcNow`, sync-over-async, interpolated log
  templates, and Compose files that mount the Docker socket, run privileged or publish a port on every interface
  ([every rule](docs/rules.md)).
- Runs typos, ruff and shellcheck (if installed) and keeps only what they report on added lines.
- Writes every failure message as an instruction: what is wrong and what to do instead. A deliberate exception
  takes a marker with a reason, `agent-checks: allow <rule> -- <why>`, and the check reports it.
- One install per repository: `agent-checks install` writes `lefthook.yml` and `.agent-checks.toml`, and moves
  existing `.githooks` scripts under lefthook.

## What it does not do

- Formatting: each stack's formatter does it better.
- Full linting of old code: it reports only lines the change adds.
- Anything that needs a build: it does not compile or run your tests. `diffcover` reads the report your own test run
  wrote. The one build-adjacent hook is `dotnet format whitespace` on pre-push, which the install writes for .NET
  repositories.
- Judge whether the code is right: it catches the shortcuts a diff shows.
- Stop a determined bypass: `--no-verify` or `LEFTHOOK=0` skip the hook, which is why the same check also runs in CI
  and the failure message tells the agent not to bypass it.

## How it works

```mermaid
flowchart LR
  A[Claude Code edit] -->|PostToolUse hook| E
  B[git commit] -->|lefthook pre-commit| E
  C[pull request] -->|GitHub Action| E
  D[your own gate] -->|check --base| E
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

`agent-checks bench` times the check over your own repository's history; recorded timings are in
[docs/benchmarks.md](docs/benchmarks.md).

## Where it is going

| What | State |
|---|---|
| Hook, git hooks, Action, diff coverage, rule replay | Works today |
| [Change record v0.1](docs/change-record-v0.1.md), a JSON attestation of what a change claims and which checks proved it: the verifier works, the format is a draft ([issue 16](https://github.com/Egoushka/agent-checks/issues/16)) | In progress |
| Install from PyPI and the GitHub Marketplace ([issue 10](https://github.com/Egoushka/agent-checks/issues/10)) | Planned |
| Candidate rules written from rejected pull requests; the replay half exists ([candidates.py](src/agent_checks/candidates.py)) | Idea |
| Mutation testing on changed code, snapshots and property tests next to the check ([what else raises quality](docs/beyond.md)) | Idea |

## Docs

- [Guide](docs/guide/index.md): install, hooks, CI, configuration and troubleshooting.
- [Timing and calibration](docs/benchmarks.md): measured latency and how the rules were tuned on real history.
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
