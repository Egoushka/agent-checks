---
title: "Troubleshooting"
description: "Fix the errors agent-checks prints, a hook that stays silent, and a check that blocks a line you meant to keep."
order: 8
section: "Reference"
---

Run `agent-checks doctor` first. It shows which engines are found, and `MISSING` on `git`, `ast-grep` or `typos` explains most odd failures.

## agent-checks: not inside a git repository

The check, `count` and `change-record --base` need a git repository. They print this and exit 3. Run the command from inside the repository or pass `-C DIR`. For `count`, every directory you pass must be a repository, and the message names the problem as `count: a directory is not inside a git repository`.

## agent-checks: .agent-checks.toml names unknown rules

A rule id in `disable`, `warn`, `error` or `[rules.<id>]` does not exist. The message lists the ids. Run `agent-checks rules` for the valid ones. Exit 3. A rule id may have been removed or renamed in a newer version, so check `agent-checks --version` against the version your repository pins.

## The check blocks a line I meant to keep

Put `agent-checks: allow <rule> -- <why>` in a comment on that line or the one above. The reason must be five characters or more, or the marker fails as `allow-without-reason`. Five rules cannot be allowed: `focused-test`, `tautology`, `merge-conflict`, `private-key`, `plaintext-env`. See [Allow markers and scope](allow-and-scope.md).

## A deleted-tests or deleted-assertions failure on a test I moved or retired

Those rules look at the whole change, so they have no line for a marker. A test moved between files in one change is not counted as deleted. When the tests are truly obsolete, rerun with the reason in the environment:

```bash
AGENT_CHECKS_ALLOW='deleted-tests: FooTests moved into BarTests' git commit
```

If the reason is under five characters, the variable is ignored and the rule still fails.

## The Claude Code hook does nothing

The hook exits 0 silently in several cases. Check each:

1. The repository has no `.agent-checks.toml` at its root. Run `agent-checks install --files-only`.
2. The file is ignored by git (`git check-ignore -q <file>` exits 0).
3. The file is outside the repository, or does not exist when the hook runs.
4. The hook is not registered, or the command is not on the `PATH` of the process Claude Code starts. Run `agent-checks hook claude` by hand with a sample payload ([Claude Code hook](claude-code-hook.md#test-it)).

## agent-checks: lefthook is not installed

`agent-checks install` wrote its files, but `lefthook` is not on your `PATH`, so the git hooks are not active. The command exits 1. Install lefthook (the message suggests `brew install lefthook`), then run `agent-checks install` again or `lefthook install`.

## agent-checks: lefthook.yml exists without an agent-checks job

`install` will not overwrite your `lefthook.yml`. Add the job it prints to the `pre-commit` section, or rerun with `--force` to replace the file:

```yaml title="lefthook.yml"
    - name: agent-checks
      run: agent-checks check --staged
```

## agent-checks: git diff ... unknown revision

The base ref you passed (or that `--base auto` chose) does not exist in this clone, so git fails and the check exits 3. In CI, use `actions/checkout` with `fetch-depth: 2` before the action, as in [GitHub Action and diff coverage](github-action.md). The action also runs `git fetch --deepen=1` when `HEAD^1` is missing. Elsewhere, pass `--base` a ref that exists in the clone, such as `--base origin/main`, after `git fetch`.

## agent-checks: <file> is not a Cobertura coverage report

`diffcover` read an XML file whose root element is not Cobertura's. Produce Cobertura XML from your test runner and pass it with `--coverage FILE`. The message reads `cannot read coverage report <path>` when the file is missing or unreadable. Both exit 3.

## agent-checks: no PR body

`change-record` printed `no PR body: pass --body FILE, or run on a pull_request event in GitHub Actions`. Outside Actions, save the body to a file and pass `--body FILE`, or pipe it with `--body -`. If the event is not a pull request, it says `... is not a pull_request event; the change-record rule runs on pull requests`.

## The change-record action fails to install

The `change-record` action installs the tool with `pipx`, while the main action uses a virtual environment since [pull request 27](https://github.com/Egoushka/agent-checks/pull/27) because some runners have no `pipx`. On such a runner, the job fails at the install step. Not verified on your runner; if you hit it, report it ([below](#report-a-problem)).

## A typo or lint warning on a word I did not change

`typos` and `ruff` findings are kept only for added lines, so the word is in a line your change touched. Switch a linter off for the repository with `linters = ["ruff"]` (leave out the ones you do not want), or allow the line with a marker.

## Report a problem

Open an issue at [github.com/Egoushka/agent-checks/issues/new/choose](https://github.com/Egoushka/agent-checks/issues/new/choose). Include:

- the version (`agent-checks --version`);
- your operating system and how you installed the tool;
- the command you ran;
- the full output, and the output of `agent-checks doctor`.
