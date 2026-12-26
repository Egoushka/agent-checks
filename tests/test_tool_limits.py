"""A tool that hangs is stopped and reported as not run; the check never passes without it."""

import io
import json
import sys
import time

import pytest

from agent_checks import cli, engine

TOOLS = {
    "ast-grep": ("a.py", "x = 1\n"),
    "typos": ("a.md", "hello\n"),
    "ruff": ("a.py", "x = 1\n"),
    "shellcheck": ("a.sh", "#!/bin/sh\necho hi\n"),
}


@pytest.fixture
def hang(repo, tmp_path_factory, monkeypatch):
    """Replace one tool with a script that never answers. `sleep` is a child of the shell and holds the pipe."""

    def _hang(name: str):
        fake = tmp_path_factory.mktemp("bin") / name
        fake.write_text("#!/bin/sh\nsleep 60\necho done\n")
        fake.chmod(0o755)
        monkeypatch.setattr(engine, "tool", lambda n: str(fake) if n == name else None)
        monkeypatch.setattr(engine, "TOOL_TIMEOUT_S", 0.5)
        repo.write(*TOOLS[name])

    return _hang


@pytest.mark.skipif(sys.platform == "win32", reason="the fake tool is a shell script")
@pytest.mark.parametrize("name", TOOLS)
def test_hung_tool_ends_and_is_not_a_pass(repo, hang, name):
    hang(name)
    start = time.monotonic()
    code, out = repo.check()
    assert time.monotonic() - start < 30, "the hung tool was not stopped"
    assert code == 4
    assert out["ok"] is False
    assert [n.split(":")[0] for n in out["not_run"]] == [name]


@pytest.mark.skipif(sys.platform == "win32", reason="the fake tool is a shell script")
def test_text_output_says_not_run_and_never_ok(repo, hang, capsys):
    hang("typos")
    assert cli.main(["check", "-C", str(repo.root)]) == 4
    out = capsys.readouterr().out
    assert "NOT RUN, typos" in out
    assert "agent-checks: ok" not in out


@pytest.mark.skipif(sys.platform == "win32", reason="the fake tool is a shell script")
def test_edit_hook_tells_the_agent_the_tool_did_not_run(repo, hang, monkeypatch, capsys):
    hang("typos")
    monkeypatch.setattr(cli, "HOOK_TOOL_TIMEOUT_S", 0.5)
    payload = {"tool_input": {"file_path": str(repo.root / "a.md")}}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
    assert cli.main(["hook", "claude"]) == 0
    context = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert "NOT RUN on a.md, typos" in context
