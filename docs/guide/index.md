---
title: "agent-checks"
description: "Fast commit and CI checks that catch what coding agents get wrong and tell the agent how to fix it."
order: 1
section: "Get started"
---

agent-checks reads the lines a change adds and fails with a message written to the coding agent that wrote them. Each message says what is wrong and what to do instead.

## What it is

A command line tool, `agent-checks`, written in Python (3.11 or newer, standard library only at run time). It runs the same check in four places:

- on a Claude Code edit, as a `PostToolUse` hook;
- on `git commit`, through [lefthook](https://lefthook.dev);
- on a pull request, as a GitHub Action;
- by hand, or from an orchestrator, with `agent-checks check --base <ref>`.

It looks only at lines the change adds: the staged changes, a branch against its base, one commit, or one file just written. Old code never blocks new work. Three passes run in parallel: regular-expression rules on the added lines, structural rules run by `ast-grep`, and the linters `typos`, `ruff` and `shellcheck`, filtered to the added lines.

The rules catch skipped, focused or tautological tests, tests with no assertion, fixed sleeps in tests, deleted tests and assertions, empty catches, `throw ex;`, `async void`, silenced warnings, weakened quality gates, stubs, TODOs with no issue, commented-out code, debugger leftovers, conflict markers, private keys, committed `.env` files and a few Docker Compose and .NET mistakes. The full list, with each rule's scope, is in [docs/rules.md](../rules.md).

## Who it is for

You run coding agents on a repository you own and want a mechanism, not a prompt file, to stop their repeatable mistakes. It works on repositories in C#, Kotlin, Java, Python, TypeScript or JavaScript, Go, shell, and Docker Compose files.

## What it is not

- It is not a formatter. Each stack's own formatter does that better.
- It is not a full linter for old code. `agent-checks check --all` audits every tracked line, but that is a report, not a gate.
- It does not run builds or tests. The one exception is `diffcover`, which reads a coverage report your tests already wrote ([GitHub Action and diff coverage](github-action.md#diff-coverage)).

## Where it stands

Version 0.1.6. It is not on PyPI or the GitHub Marketplace yet ([issue 10](https://github.com/Egoushka/agent-checks/issues/10)); install it from a git tag ([Quickstart](quickstart.md)). The change-record format is a draft (v0.1) tracked in [issue 16](https://github.com/Egoushka/agent-checks/issues/16).

## Where to go next

- [Quickstart](quickstart.md): install it and see a first failure.
- [Claude Code hook](claude-code-hook.md), [GitHub Action and diff coverage](github-action.md), [Allow markers and scope](allow-and-scope.md), [Change records](change-records.md): the tasks.
- [Configuration and commands](configuration.md): every command, option, environment variable and config key.
- [Troubleshooting](troubleshooting.md).

## Report a problem

Open an issue at [github.com/Egoushka/agent-checks/issues/new/choose](https://github.com/Egoushka/agent-checks/issues/new/choose). Include:

- the version (`agent-checks --version`);
- your operating system and how you installed it;
- the command you ran;
- the full output, and the output of `agent-checks doctor`.
