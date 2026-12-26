"""agent-checks: fast diff checks that tell coding agents what to fix."""

import os


def __getattr__(name: str) -> str:
    """`__version__`, stated once in pyproject.toml and looked up on first use, so a `check` or `hook` run pays nothing for it."""
    if name != "__version__":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = globals()[name] = _version()
    return value


def _version() -> str:
    # The checkout's pyproject.toml comes first: metadata from an editable or an older install lags behind a version bump.
    try:
        with open(os.path.join(os.path.dirname(__file__), "..", "..", "pyproject.toml"), "rb") as f:
            import tomllib

            project = tomllib.load(f)["project"]
    except (OSError, KeyError, ValueError):
        project = {}  # no readable pyproject.toml beside the package: it is installed
    if project.get("name") == "agent-checks":
        return project["version"]
    from importlib import metadata

    return metadata.version("agent-checks")
