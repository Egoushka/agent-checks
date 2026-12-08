from pathlib import Path

import pytest

from agent_checks import __version__, cli, doctor

FAKE_SECRETS = (
    "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8",
    "sk-" + "planted0123456789abcdefXYZ",
    "https://planted-user:planted-pass@example.com/repo.git",
    "100.64.7.9",
    "192.168.1.77",
    "planted-box.ts.net",
    "planted-host.lab",
)


def test_report_has_the_four_sections_and_the_version(capsys, monkeypatch):
    monkeypatch.setattr(doctor, "checks", lambda: [("git", True, "found")])
    assert cli.main(["doctor"]) == 0
    out = capsys.readouterr().out
    for heading in ("### Tool", "### Platform", "### Configuration", "### Checks"):
        assert heading in out
    assert f"version: {__version__}" in out
    assert "- git: ok, found" in out


def test_planted_secrets_in_env_and_tool_output_never_reach_the_report(capsys, monkeypatch, tmp_path):
    for i, secret in enumerate(FAKE_SECRETS):
        monkeypatch.setenv(f"AGENT_CHECKS_PLANTED_{i}", secret)
    monkeypatch.setenv("AGENT_CHECKS_ALLOW", FAKE_SECRETS[0])
    monkeypatch.setenv("AGENT_CHECKS_BASE", FAKE_SECRETS[2])
    monkeypatch.setenv("AGENT_CHECKS_SCOPE", FAKE_SECRETS[3])
    # a tool whose version line leaks a secret, a home path and a private host must be redacted too
    leaky = [("git", True, f"{' '.join(FAKE_SECRETS)} {Path.home()}/bin/git")]
    monkeypatch.setattr(doctor, "checks", lambda: leaky)
    cli.main(["doctor"])
    out = capsys.readouterr().out
    for secret in FAKE_SECRETS:
        assert secret not in out
    assert "planted-pass" not in out
    assert str(Path.home()) not in out
    assert "AGENT_CHECKS_ALLOW: set" in out
    assert "AGENT_CHECKS_BASE: set" in out


def test_settings_report_names_and_whether_set_only(monkeypatch):
    monkeypatch.delenv("AGENT_CHECKS_ALLOW", raising=False)
    out = doctor.render([("git", True, "found")], env={"AGENT_CHECKS_BASE": FAKE_SECRETS[0]})
    assert "AGENT_CHECKS_ALLOW: not set" in out
    assert "AGENT_CHECKS_BASE: set" in out
    assert FAKE_SECRETS[0] not in out


def test_exit_code_is_1_when_a_required_check_fails(capsys, monkeypatch):
    monkeypatch.setattr(doctor, "checks", lambda: [("git", True, "found"), ("typos", False, "missing, required")])
    assert cli.main(["doctor"]) == 1
    assert "- typos: fail, missing, required" in capsys.readouterr().out


@pytest.mark.parametrize("text", ["/usr/lib/python3.13/site-packages/agent_checks/cli.py", "ast-grep 0.39.5"])
def test_ordinary_text_is_left_alone(text):
    assert doctor.redact(text, home="/nonexistent-home") == text
