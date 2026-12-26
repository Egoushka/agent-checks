import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from agent_checks import __version__, cli

ROOT = Path(__file__).resolve().parents[1]


def test_version_prints_name_and_version_then_exits_0(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out == f"agent-checks {__version__}\n"


def test_version_is_the_one_pyproject_states():
    assert __version__ == tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]


def copied_package_version(site: Path) -> str:
    """`--version` of the package copied into `site`, in a fresh interpreter."""
    shutil.copytree(ROOT / "src/agent_checks", site / "agent_checks", ignore=shutil.ignore_patterns("__pycache__"))
    env = {**os.environ, "PYTHONPATH": str(site)}
    return subprocess.run([sys.executable, "-m", "agent_checks", "--version"], env=env, cwd=site, capture_output=True, text=True, check=True).stdout


def test_a_source_checkout_follows_a_bump_of_pyproject_alone(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "agent-checks"\nversion = "9.9.9"\n')
    assert copied_package_version(tmp_path / "src") == "agent-checks 9.9.9\n"


def test_an_installed_package_reports_its_metadata_version(tmp_path):
    site = tmp_path / "site-packages"
    info = site / "agent_checks-7.7.7.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text("Metadata-Version: 2.1\nName: agent-checks\nVersion: 7.7.7\n")
    assert copied_package_version(site) == "agent-checks 7.7.7\n"
