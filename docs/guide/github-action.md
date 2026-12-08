---
title: "GitHub Action and diff coverage"
description: "Check the lines a pull request adds in GitHub Actions, and require that tests run them."
order: 4
section: "Guides"
---

In CI the check compares the pull request with its base and fails on any problem in the lines it adds.

## Add the check to a repository

Add a workflow. `agent-checks install` writes this file for repositories whose `origin` is on GitHub, if it does not exist yet:

```yaml title=".github/workflows/agent-checks.yml"
name: agent-checks
on: pull_request
permissions:
  contents: read
jobs:
  agent-checks:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 2
      - uses: Egoushka/agent-checks@v0.1.6
```

`fetch-depth: 2` matters: the check needs the base commit. The action installs the tool into a virtual environment and runs `agent-checks check --base "$BASE" --format github`, so each finding becomes an annotation on the line. Its one input, `base`, defaults to `auto`: on a pull request checkout, the first parent of the merge commit.

You know it worked when a pull request that adds a skipped test fails the `agent-checks` job with an annotation on that line.

## Diff coverage

`agent-checks diffcover` reports what share of the added executable lines your tests run. It reads a Cobertura XML file (`coverage.xml` by default) that your test run wrote.

```bash
agent-checks diffcover --base origin/main --fail-under 80
```

`--fail-under` defaults to 80 (`DEFAULT_FAIL_UNDER` in [diffcover.py](../../src/agent_checks/diffcover.py)).

Add `--report-only` to print the result and always exit 0, for a first week of baseline. Output when the share is too low:

```text
agent-checks diff-coverage: 50% of 4 added executable lines are run by tests (need 80%)

No test runs these added lines. Add a test that executes them and asserts on the outcome; do not mark them `pragma: no cover` or exclude the file to get past the check.
  src/app.py:12-13
```

The numbers above are an example of the format. [docs/beyond.md](../beyond.md) explains diff coverage and the other ways to raise agent code quality. Exit code 1 means the share is under `--fail-under`; a report that is not Cobertura XML exits 3.

## Check a pull request body

The `change-record` action fails a pull request whose body lacks the required fields. See [Change records](change-records.md).
