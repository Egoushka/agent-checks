---
title: "Claude Code hook"
description: "Run agent-checks after every edit Claude Code makes, so a problem comes back to the agent before it moves on."
order: 3
section: "Guides"
---

The hook checks the lines Claude Code just wrote in one file. If it finds a problem, it prints the message to stderr and exits 2, which puts the message in front of the agent.

## Turn it on for a repository

The hook does nothing in a repository without `.agent-checks.toml` (the check is opt-in per repo, see `cmd_hook` in [cli.py](../../src/agent_checks/cli.py)). Create the file with `agent-checks install`, or by hand:

```bash
agent-checks install --files-only
```

`--files-only` writes the files and leaves git hooks alone. Any `.agent-checks.toml`, even an empty one, turns the hook on.

## Register the hook

Register one `PostToolUse` hook on `Edit|Write|MultiEdit` that runs `agent-checks hook claude`. The repository states the matcher and the command; the JSON below is Claude Code's settings format, which this repository does not ship (not verified here), so check it against Claude Code's own documentation:

```json title=".claude/settings.json"
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit",
        "hooks": [{ "type": "command", "command": "agent-checks hook claude" }]
      }
    ]
  }
}
```

## What the hook does

It reads the tool call as JSON on stdin and takes `tool_input.file_path` (or `notebook_path`). It then exits 0, saying nothing, when any of these hold:

- the input is not JSON, or has no path;
- the file does not exist;
- the file is not in a git repository, or the repository has no `.agent-checks.toml`;
- the file is outside the repository root, or git ignores it.

Otherwise it checks that file's working-tree changes. With no findings it exits 0. With findings it prints "agent-checks found problems in lines you just wrote in <file>. Fix them now, before moving on.", the problems, and the line "Fix each one at its cause in your next edit. Do not weaken the rule or move the code elsewhere to get past it." Then it exits 2.

## Test it

Pipe a tool call to the command yourself:

```bash
echo '{"tool_input":{"file_path":"/abs/path/to/repo/sample.py"}}' | agent-checks hook claude
echo "exit $?"
```

You know it works when a file with a problem prints the message and exit 2, and a clean file exits 0 with no output. If it exits 0 on a bad file, see [the hook does nothing](troubleshooting.md#the-claude-code-hook-does-nothing).
