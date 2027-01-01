import io
import json
import shutil
import sys

from agent_checks import cli


def run_hook(monkeypatch, capsys, payload):
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    code = cli.main(["hook", "claude"])
    return code, capsys.readouterr().err


def test_hook_blocks_with_message(repo, monkeypatch, capsys):
    repo.write("src/A.cs", "public async void Run() { await F(); }\n")
    code, err = run_hook(monkeypatch, capsys, {"tool_name": "Write", "tool_input": {"file_path": str(repo.root / "src/A.cs")}})
    assert code == 2
    assert "async-void" in err and "src/A.cs:1" in err and "Return Task" in err


def test_hook_advises_on_a_sleep_and_refuses_a_source_text_test(repo, monkeypatch, capsys):
    """Through the hook a warn smell reaches the agent as context and passes; source-text-in-test refuses."""

    def hook(path, text):
        repo.write(path, text)
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_name": "Write", "tool_input": {"file_path": str(repo.root / path)}})))
        return cli.main(["hook", "claude"]), capsys.readouterr()

    repo.write("tool.py", "def f():\n    return 'restart'\n")  # source-text refuses only a read of a source file the repo has
    code, out = hook("tests/test_wait.py", "import time\n\nfrom tool import f\n\n\ndef test_a():\n    time.sleep(2)\n    assert f()\n")
    advice = json.loads(out.out)["hookSpecificOutput"]
    assert code == 0 and advice["hookEventName"] == "PostToolUse"
    assert "sleep-in-test" in advice["additionalContext"] and "tests/test_wait.py:7" in advice["additionalContext"]

    code, out = hook("tests/test_text.py", "def test_a():\n    src = open('tool.py').read()\n    assert 'restart' in src\n")
    assert code == 2 and "source-text-in-test" in out.err and not out.out


def test_hook_is_quiet_on_clean_file(repo, monkeypatch, capsys):
    repo.write("src/A.cs", "public async Task Run() { await F(); }\n")
    code, err = run_hook(monkeypatch, capsys, {"tool_name": "Edit", "tool_input": {"file_path": str(repo.root / "src/A.cs")}})
    assert (code, err) == (0, "")


def test_hook_needs_opt_in(repo, monkeypatch, capsys):
    (repo.root / ".agent-checks.toml").unlink()
    repo.write("src/A.cs", "public async void Run() { await F(); }\n")
    code, _ = run_hook(monkeypatch, capsys, {"tool_name": "Write", "tool_input": {"file_path": str(repo.root / "src/A.cs")}})
    assert code == 0


def test_hook_reads_the_config_on_origin_main_when_the_tree_has_none(repo, monkeypatch, capsys):
    """A branch or checkout cut before the repo opted in is still checked, by main's config."""

    def write_bad():
        repo.write("src/A.cs", "public async void Run() { await F(); }\n")
        return run_hook(monkeypatch, capsys, {"tool_name": "Write", "tool_input": {"file_path": str(repo.root / "src/A.cs")}})

    repo.write(".agent-checks.toml", "disable = []\n")
    repo.commit("opted in")
    repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
    (repo.root / ".agent-checks.toml").unlink()
    code, err = write_bad()
    assert code == 2 and "async-void" in err

    repo.write(".agent-checks.toml", 'disable = ["async-void"]\n')  # the tree's own file wins
    assert write_bad()[0] == 0


def test_hook_ignores_non_repo_and_bad_payload(tmp_path, monkeypatch, capsys):
    (tmp_path / "x.cs").write_text("public async void Run() {}\n")
    assert run_hook(monkeypatch, capsys, {"tool_input": {"file_path": str(tmp_path / "x.cs")}})[0] == 0
    monkeypatch.setattr(sys, "stdin", io.StringIO("not json"))
    assert cli.main(["hook", "claude"]) == 0


def test_install_files_only_leaves_hooks_alone(repo):
    repo.git("config", "core.hooksPath", ".githooks")
    (repo.root / ".githooks").mkdir()
    (repo.root / ".githooks" / "pre-commit").write_text("#!/bin/sh\ngitleaks git --staged\n")
    repo.git("remote", "add", "origin", "https://github.com/x/y.git")
    assert cli.main(["install", str(repo.root), "--files-only"]) == 0
    text = (repo.root / "lefthook.yml").read_text()
    assert "agent-checks check --staged" in text and "run: .githooks/pre-commit" in text
    assert "gitleaks" not in text  # the repo's own pre-commit already runs it
    assert "\n\n\n" not in text
    assert "Egoushka/agent-checks@v" in (repo.root / ".github/workflows/agent-checks.yml").read_text()
    assert repo.git("config", "--local", "--get", "core.hooksPath").strip() == ".githooks"


def test_install_warns_when_betterleaks_is_missing(repo, tmp_path_factory, monkeypatch, capsys):
    tools = tmp_path_factory.mktemp("bin")
    (tools / "git").symlink_to(shutil.which("git"))
    lefthook = tools / "lefthook"
    lefthook.write_text('#!/bin/sh\ntest "$1" = install\n')
    lefthook.chmod(0o755)
    monkeypatch.setenv("PATH", str(tools))

    assert cli.main(["install", str(repo.root)]) == 0
    assert "betterleaks git --staged" in (repo.root / "lefthook.yml").read_text()
    warning = capsys.readouterr().out
    assert "betterleaks is not installed" in warning
    assert "commits will fail" in warning

    repo.write("lefthook.yml", "pre-commit:\n  jobs:\n    - run: agent-checks check --staged\n")
    assert cli.main(["install", str(repo.root)]) == 0
    assert "commits will fail" not in capsys.readouterr().out

    (tools / "betterleaks").symlink_to(lefthook)
    assert cli.main(["install", str(repo.root), "--force"]) == 0
    assert "commits will fail" not in capsys.readouterr().out


def test_install_writes_betterleaks_and_zizmor(repo):
    repo.write(".github/workflows/ci.yml", "name: ci\non: push\njobs: {}\n")
    repo.git("add", "-A")
    repo.git("commit", "-qm", "workflows")
    assert cli.main(["install", str(repo.root), "--files-only"]) == 0
    text = (repo.root / "lefthook.yml").read_text()
    assert "betterleaks git --staged --redact --no-banner --disable-rule generic-password,generic-credential-uri" in text
    assert "gitleaks" not in text
    assert "zizmor --offline --no-progress {staged_files}" in text
    assert "hash-pin" in (repo.root / ".github/zizmor.yml").read_text()


def test_install_skips_zizmor_without_workflows(repo):
    assert cli.main(["install", str(repo.root), "--files-only"]) == 0
    assert "zizmor" not in (repo.root / "lefthook.yml").read_text()
    assert not (repo.root / ".github/zizmor.yml").exists()
