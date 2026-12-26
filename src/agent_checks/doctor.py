"""`agent-checks doctor`: one paste-able markdown report for a bug report. Prints only; sends nothing anywhere."""

from __future__ import annotations

import json
import os
import platform
import re
import subprocess
import sys
from importlib import metadata
from pathlib import Path

from . import __version__, engine

# Setting names that change behaviour. The report says whether each is set, never what it holds.
SETTINGS = ("AGENT_CHECKS_ALLOW", "AGENT_CHECKS_BASE", "AGENT_CHECKS_SCOPE", "GITHUB_BASE_REF", "GITHUB_EVENT_NAME", "GITHUB_EVENT_PATH")

_REDACTIONS = (
    (re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^\s/@:]+(?::[^\s/@]*)?@"), lambda m: m.group(0).split("://")[0] + "://<redacted>@"),
    (re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,}|sk-[A-Za-z0-9_-]{16,}|xox[abprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]*)"), "<token>"),
    (re.compile(r"\b[A-Fa-f0-9]{40,}\b|\b(?=[A-Za-z0-9_-]*\d)(?=[A-Za-z0-9_-]*[A-Za-z])[A-Za-z0-9_-]{32,}\b"), "<token>"),
    (re.compile(r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}\b|\b10\.\d{1,3}\.\d{1,3}\.\d{1,3}\b|\b192\.168\.\d{1,3}\.\d{1,3}\b|\b172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}\b"), "<private-address>"),
    (re.compile(r"\b[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:lab|ts\.net|internal|local|lan|home\.arpa)\b"), "<private-host>"),
)


def redact(text: str, home: str | None = None) -> str:
    home = home or str(Path.home())
    if home and home not in ("/", ""):
        text = text.replace(home, "~")
    for pattern, repl in _REDACTIONS:
        text = pattern.sub(repl, text)
    return text


def _recorded_commit() -> str | None:
    try:
        direct = metadata.distribution("agent-checks").read_text("direct_url.json")
        commit = json.loads(direct).get("vcs_info", {}).get("commit_id") if direct else None
    except (metadata.PackageNotFoundError, ValueError, OSError):
        return None  # a source checkout or an unreadable record: the caller asks git instead
    return str(commit)[:12] if commit else None


def _git_commit() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "--short=12", "HEAD"], cwd=Path(__file__).resolve().parent, capture_output=True, text=True, check=False)
    except OSError:
        return None  # no git on PATH: the git check reports the missing tool
    return out.stdout.strip() or None if out.returncode == 0 else None


def _commit() -> str:
    """The commit the install was built from: pip/uv record it for a git install; a source checkout answers git itself."""
    return _recorded_commit() or _git_commit() or "unknown"


def _tool_version(path: str) -> str:
    try:
        out = subprocess.run([path, "--version"], capture_output=True, text=True, check=False, timeout=engine.TOOL_TIMEOUT_S)
    except OSError:
        return ""
    return (out.stdout or out.stderr).strip().splitlines()[0] if (out.stdout or out.stderr).strip() else ""


def checks() -> list[tuple[str, bool, str]]:
    """Every check: (name, ok, one line). Required tools fail the report; optional ones only say absent."""
    from .engine import tool

    rows: list[tuple[str, bool, str]] = []
    for name, need in (("git", True), ("ast-grep", True), ("typos", True), ("ruff", False), ("shellcheck", False), ("betterleaks", False), ("zizmor", False), ("lefthook", False)):
        path = tool(name) or (tool("sg") if name == "ast-grep" else None)
        if path:
            try:
                rows.append((name, True, _tool_version(path) or "found"))
            except subprocess.TimeoutExpired:
                rows.append((name, False, f"NOT RUN, --version gave no answer in {engine.TOOL_TIMEOUT_S:g} s"))
        elif need:
            rows.append((name, False, "missing, required"))
        else:
            rows.append((name, True, "absent, optional"))
    return rows


def render(rows: list[tuple[str, bool, str]], env: dict[str, str] | None = None) -> str:
    env = os.environ if env is None else env
    lines = [
        "## agent-checks doctor",
        "",
        "### Tool",
        f"- name: agent-checks\n- version: {__version__}\n- commit: {_commit()}",
        "",
        "### Platform",
        f"- os: {platform.system()} {platform.release()}\n- arch: {platform.machine()}\n- runtime: Python {platform.python_version()}",
        "",
        "### Configuration",
    ]
    lines += [f"- {name}: {'set' if env.get(name) else 'not set'}" for name in SETTINGS]
    lines += ["", "### Checks"]
    lines += [f"- {name}: {'ok' if ok else 'fail'}, {detail}" for name, ok, detail in rows]
    return redact("\n".join(lines)) + "\n"


def run() -> int:
    rows = checks()
    sys.stdout.write(render(rows))
    return 0 if all(ok for _, ok, _ in rows) else 1
