---
title: "Change records"
description: "Require every pull request body to say what it implements, claims, proved, may touch, risks and who wrote it."
order: 6
section: "Guides"
---

A change record is six labelled lines in a pull request body. `agent-checks change-record` fails the pull request when a line is missing or wrong, or when the change touches a file outside its declared scope.

## Write the six lines

```text
Spec:   docs/specs/billing.md
Claim:  owner/repo#42
Checks: tests/test_billing.py::test_refund  pass  run 9871
Scope:  src/billing/**, tests/billing/**
Risk:   none
Agent:  run-123, claude-sonnet, 0.80
```

A label may be bold (`**Spec:**`), in a list item (`- Spec:`) or in any case. A value may sit on the label's line or on the indented or list lines below it. The rules, with the format of each field:

| Field | Passes when |
|---|---|
| `Spec` | a `docs/specs/*.md` path or an `http(s)` URL |
| `Claim` | `owner/repo#n` |
| `Checks` | `<test id>  pass  run <id>` on one line per check |
| `Scope` | globs, comma or space separated |
| `Risk` | one or more of `none`, `migration`, `secrets`, `deploy`, `public-api`; `none` stands alone |
| `Agent` | `<run id>, <model>, <cost>`, or `none` for a change written by hand |

The source is [change_record.py](../../src/agent_checks/change_record.py) and the spec is [docs/specs/change-record-rule.md](../specs/change-record-rule.md). The JSON form of the same record is [docs/change-record-v0.1.md](../change-record-v0.1.md).

## Check a body locally

Save the body to a file and run:

```bash
agent-checks change-record --body pr.md --base origin/main
```

With `--base`, every changed file is also checked against `Scope`. You know it worked when it exits 0. A failure prints one problem per line with the text to add.

## Require it in CI

Add the action to a job on `pull_request`, with types `opened`, `edited` and `synchronize`, so editing the body reruns it. Make the job a required status check.

```yaml title=".github/workflows/change-record.yml"
name: change-record
on:
  pull_request:
    types: [opened, edited, synchronize]
permissions:
  contents: read
jobs:
  change-record:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 2
      - uses: Egoushka/agent-checks/change-record@v0.1.6
```

## Verify the JSON form

`agent-checks verify-record change-record.json` checks a record written as an in-toto statement and reports checks that did not pass. Exit 0 means valid, 1 means invalid or a recorded check did not pass, 3 means the file cannot be read.
