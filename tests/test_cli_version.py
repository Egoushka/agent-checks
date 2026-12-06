import pytest

from agent_checks import __version__, cli


def test_version_prints_name_and_version_then_exits_0(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out == f"agent-checks {__version__}\n"
