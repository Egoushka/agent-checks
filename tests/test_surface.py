"""The public CLI surface: every subcommand, held by name. Adding or removing one fails here on purpose:
change the list in the same commit and bump the version by the rule (a new subcommand is a minor, a removed one a major)."""
import argparse

from agent_checks.cli import build_parser

SUBCOMMANDS = [
    "bench",
    "candidates",
    "change-record",
    "check",
    "count",
    "diffcover",
    "doctor",
    "hook",
    "install",
    "rules",
    "verify-record",
]


def test_subcommands_are_the_listed_public_surface():
    sub = next(a for a in build_parser()._actions if isinstance(a, argparse._SubParsersAction))
    assert sorted(sub.choices) == SUBCOMMANDS, (
        "the CLI subcommands changed: update SUBCOMMANDS in tests/test_surface.py on purpose, "
        "then bump the version by the rule (a new subcommand is a minor, a removed or renamed one a major)"
    )
