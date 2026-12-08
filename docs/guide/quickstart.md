---
title: "Quickstart"
description: "Install agent-checks, make one bad change, and see the check fail with a message to the agent."
order: 2
section: "Get started"
---

You install the tool, stage a change with a skipped test and an empty catch, and read what the check says.

## Install

You need Python 3.11 or newer (`requires-python` in [pyproject.toml](../../pyproject.toml)), git, and [uv](https://docs.astral.sh/uv/). The engines `ast-grep`, `typos` and `ruff` arrive as Python wheels, so one command installs everything the check needs.

```bash
uv tool install git+https://github.com/Egoushka/agent-checks@v0.1.6
agent-checks --version
```

The second command prints `agent-checks 0.1.6`.

> [!NOTE]
> The package is not on PyPI yet, so `uv tool install agent-checks` does not work. Install from the git tag. To work from a clone instead, run `uv sync` in it and call `uv run agent-checks`.

`shellcheck` is optional. Without it the shell lint pass is skipped. `lefthook`, `betterleaks` and `zizmor` are only needed for the commit hooks that `agent-checks install` writes. Run `agent-checks doctor` to see which are present:

```console
$ agent-checks doctor
ok       git         /usr/bin/git
ok       ast-grep    /home/you/.local/share/uv/tools/agent-checks/bin/ast-grep
ok       typos       /home/you/.local/share/uv/tools/agent-checks/bin/typos
ok       ruff        /home/you/.local/share/uv/tools/agent-checks/bin/ruff
absent   shellcheck
ok       betterleaks /usr/local/bin/betterleaks
ok       zizmor      /usr/local/bin/zizmor
absent   lefthook
```

`MISSING` on `git`, `ast-grep` or `typos` means the check cannot run and `doctor` exits 1. `absent` on the others is allowed.

## Run it once

In any git repository, add a file with two mistakes and stage it:

```bash
cd your-repo
cat > sample.py <<'PY'
import pytest

@pytest.mark.skip
def test_a():
    assert True

def f():
    try:
        x = 1
    except Exception:
        pass
PY
git add sample.py
agent-checks check --staged
```

You get four problems, each with the file and line and a message that tells the agent what to do. The output starts like this:

```text
agent-checks: 4 problems in the lines this change adds.

skip-test: You disabled a test. A skipped test hides the bug it was written to catch. Fix the code or the test so it passes; if the test is obsolete, delete it and say why in the commit.
  sample.py:3  | @pytest.mark.skip
  If this is deliberate, put `agent-checks: allow skip-test -- <why>` in a comment on this line or the one above.
```

The other three are `tautology` (`assert True`), `ruff` (an unused variable) and `empty-catch`.

## How you know it worked

- `agent-checks check --staged` prints the problems and exits 1.
- After you remove the sample (`git rm -f sample.py`), the same command prints `agent-checks: ok (0 files, 0 added lines)` and exits 0.

Exit codes: 0 clean, 1 findings, 3 a usage or git error.

## Turn it on for a repository

`agent-checks install` writes `lefthook.yml` and `.agent-checks.toml`, detects the stacks in the repo, and runs `lefthook install`. See what it would do first:

```bash
agent-checks install --dry-run
agent-checks install
```

Creating `.agent-checks.toml` also turns on the Claude Code hook for that repo ([Claude Code hook](claude-code-hook.md)). What `install` writes, and its flags, are in [Configuration and commands](configuration.md#agent-checks-install).
