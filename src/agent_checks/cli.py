"""agent-checks: fast diff checks whose failure messages tell a coding agent what to fix."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from . import candidates, change_record, diffcover, gitdiff, install, record, testsmells
from . import rules as R
from .engine import HOOK_TOOL_TIMEOUT_S, Checker, Config, Finding, Result

MAX_PER_RULE = 20
FOOTER = "Fix each one at its cause, then run the same command again. Do not bypass the check (--no-verify, LEFTHOOK=0) or weaken the rule to get past it."
HOOK_FOOTER = "Fix each one at its cause in your next edit. Do not weaken the rule or move the code elsewhere to get past it."


class _Version(argparse.Action):
    """argparse's `version` action, asking for the version only when --version is given."""

    def __init__(self, option_strings, dest, **kwargs):
        super().__init__(option_strings, argparse.SUPPRESS, nargs=0, default=argparse.SUPPRESS, help="show program's version number and exit")

    def __call__(self, parser, namespace, values, option_string=None):
        from . import __version__

        print(f"agent-checks {__version__}")
        parser.exit()


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="agent-checks", description=__doc__)
    ap.add_argument("--version", action=_Version)
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("check", help="check the lines a change adds")
    c.add_argument("-C", dest="dir", default=".", help="run in this directory")
    mode = c.add_mutually_exclusive_group()
    mode.add_argument("--staged", action="store_true", help="the index (pre-commit)")
    mode.add_argument(
        "--base", metavar="REF", help="working tree against merge-base(REF, HEAD); 'auto' picks the PR base in CI; default: $AGENT_CHECKS_BASE when set"
    )
    mode.add_argument("--commit", metavar="SHA", help="what one commit adds")
    mode.add_argument("--all", action="store_true", help="every line of every tracked file (audit, not a gate)")
    c.add_argument("--format", choices=["text", "json", "github"], default="text")
    c.add_argument("--timing", action="store_true", help="print timings to stderr")
    c.add_argument("--tests-only", action="store_true", help="only what a new test must not do (data/test-smells.toml); needs no other tool")
    c.add_argument("paths", nargs="*", help="limit to these paths")

    d = sub.add_parser("diffcover", help="fail when too few of the executable lines a change adds are run by tests")
    d.add_argument("-C", dest="dir", default=".", help="run in this directory")
    d.add_argument("--coverage", default="coverage.xml", metavar="FILE", help="Cobertura XML written by the test run (default: coverage.xml)")
    d.add_argument("--base", metavar="REF", help="diff against merge-base(REF, HEAD); 'auto' picks the PR base in CI; default: $AGENT_CHECKS_BASE, else HEAD")
    d.add_argument("--fail-under", type=float, default=diffcover.DEFAULT_FAIL_UNDER, metavar="PERCENT")
    d.add_argument("--report-only", action="store_true", help="print the result but always exit 0 (the first week, to see the baseline)")
    d.add_argument("--format", choices=["text", "github"], default="text")

    v = sub.add_parser("verify-record", help="fail unless a change record (an in-toto Statement) is well formed and every check in it passed")
    v.add_argument("file", help="the Statement, as JSON")
    v.add_argument("--format", choices=["text", "github"], default="text")

    cr = sub.add_parser(
        "change-record", help="fail unless a pull request body carries Spec, Claim, Checks, Scope, Risk and Agent, and the change stays in Scope"
    )
    cr.add_argument("-C", dest="dir", default=".", help="run in this directory")
    cr.add_argument("--body", metavar="FILE", help="the PR body as a file ('-' for stdin); default: the pull_request body in $GITHUB_EVENT_PATH")
    cr.add_argument("--base", metavar="REF", help="check changed files against Scope, diffing merge-base(REF, HEAD); 'auto' picks the PR base in CI")
    cr.add_argument("--format", choices=["text", "github"], default="text")

    h = sub.add_parser("hook", help="run as an agent hook (reads the hook payload on stdin)")
    h.add_argument("agent", choices=["claude"])

    i = sub.add_parser("install", help="set up lefthook and agent-checks in a repo")
    i.add_argument("dir", nargs="?", default=".")
    i.add_argument("--force", action="store_true", help="overwrite an existing lefthook.yml")
    i.add_argument("--dry-run", action="store_true")
    i.add_argument("--files-only", action="store_true", help="write the files but leave git hooks and core.hooksPath alone (activate after the PR merges)")

    r = sub.add_parser("rules", help="list the rules")
    r.add_argument("--markdown", action="store_true")
    r.add_argument("--tests-json", action="store_true", help="the test smells with their patterns, for a tool that advises before a test is written")

    b = sub.add_parser("bench", help="time the check over the last N commits of a repo")
    b.add_argument("-C", dest="dir", default=".")
    b.add_argument("-n", type=int, default=20)

    n = sub.add_parser("count", help="print the number of open findings across repos as {findings, asOf}, with no repo or file names")
    n.add_argument("dirs", nargs="+", metavar="DIR", help="repos to audit (every tracked line, as check --all)")
    n.add_argument("--out", metavar="FILE", help="write the JSON here (atomically) instead of stdout")

    k = sub.add_parser(
        "candidates",
        help="replay candidate ast-grep rules on real history; a rule that fires on an already-accepted commit stays hand-written",
    )
    k.add_argument("rule_dir", metavar="RULE_DIR", help="directory of candidate rule YAML files, shaped like src/agent_checks/data/rules")
    k.add_argument("dirs", nargs="+", metavar="DIR", help="repos to replay against")
    k.add_argument("-n", type=int, default=40, metavar="N", help="non-merge commits per repo (default: 40)")
    k.add_argument("--format", choices=["text", "json"], default="text")

    sub.add_parser("doctor", help="print a redacted, paste-able report (tool, platform, settings, checks) for a bug report; sends nothing")

    return ap


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    try:
        return {
            "check": cmd_check,
            "diffcover": cmd_diffcover,
            "verify-record": cmd_verify_record,
            "change-record": cmd_change_record,
            "hook": cmd_hook,
            "install": cmd_install,
            "rules": cmd_rules,
            "bench": cmd_bench,
            "count": cmd_count,
            "candidates": cmd_candidates,
            "doctor": cmd_doctor,
        }[a.cmd](a)
    except (gitdiff.GitError, ValueError) as e:
        print(f"agent-checks: {e}", file=sys.stderr)
        return 3


# --- check ---


def collect(root: Path, a) -> tuple[list[gitdiff.FileChange], Path | None]:
    paths = a.paths or None
    if a.staged:
        return gitdiff.staged(root)
    if a.commit:
        return gitdiff.commit(root, a.commit)
    if a.all:
        return gitdiff.all_files(root, paths), None
    # An orchestrator that runs commands as argv, without a shell, sets the base in the environment.
    base = a.base or (None if (a.staged or a.commit or a.all) else os.environ.get("AGENT_CHECKS_BASE") or None)
    if base:
        ref = resolve_base(root, base)
        return gitdiff.worktree(root, gitdiff.merge_base(root, ref), paths), None
    if gitdiff.git(root, "diff", "--cached", "--name-only", check=False).strip():
        return gitdiff.staged(root)
    return gitdiff.worktree(root, None, paths), None


def resolve_base(root: Path, base: str) -> str:
    if base != "auto":
        return base
    # On a GitHub pull_request checkout HEAD is the merge commit; its first parent is the base.
    parents = gitdiff.git(root, "rev-list", "--parents", "-n", "1", "HEAD", check=False).decode().split()
    if os.environ.get("GITHUB_EVENT_NAME", "").startswith("pull_request") and len(parents) == 3:
        return "HEAD^1"
    if os.environ.get("GITHUB_BASE_REF"):
        return f"origin/{os.environ['GITHUB_BASE_REF']}"
    head = gitdiff.git(root, "symbolic-ref", "-q", "refs/remotes/origin/HEAD", check=False).decode().strip()
    return head or "HEAD~1"


def run_check(root: Path, changes: list[gitdiff.FileChange], tests_only: bool = False, config: str | None = None, tool_timeout: float | None = None) -> Result:
    cfg = Config.load(root, config)
    if tests_only:
        cfg.disable |= set(R.BY_ID) - {m.id for m in testsmells.smells()} - {"allow-without-reason"}
        cfg.linters = set()
    return Checker(root, cfg, scope=gitdiff.scope_globs(root), tool_timeout=tool_timeout).run(changes)


def cmd_check(a) -> int:
    t0 = time.perf_counter()
    root = gitdiff.toplevel(Path(a.dir))
    if root is None:
        print("agent-checks: not inside a git repository", file=sys.stderr)
        return 3
    changes, tmp = collect(root, a)
    t1 = time.perf_counter()
    try:
        res = run_check(root, changes, a.tests_only)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    t2 = time.perf_counter()
    emit(res, a.format, sys.stdout)
    if a.timing:
        print(f"agent-checks: {res.files} files, {res.lines} added lines; diff {1000 * (t1 - t0):.0f} ms, rules {1000 * (t2 - t1):.0f} ms", file=sys.stderr)
    if res.findings:
        return 1
    return 4 if res.not_run else 0


def emit(res: Result, fmt: str, out) -> None:
    if fmt == "json":
        from . import __version__

        json.dump(
            {
                "version": __version__,
                "ok": not res.findings and not res.not_run,
                "not_run": res.not_run,
                "files": res.files,
                "lines": res.lines,
                "findings": [f.to_json() for f in res.findings],
                "warnings": [f.to_json() for f in res.warnings],
                "allowed": [f.to_json() for f in res.allowed],
            },
            out,
            indent=2,
        )
        out.write("\n")
        return
    if fmt == "github":
        for f in res.findings:
            r = R.BY_ID[f.rule.split(":")[0]]
            msg = (f"{f.detail}. " if f.detail else "") + r.message
            out.write(f"::error file={f.path},line={max(f.line, 1)},title=agent-checks {f.rule}::{msg}\n")
        for f in res.warnings:
            out.write(f"::warning file={f.path},line={max(f.line, 1)},title=agent-checks {f.rule}::{f.detail or R.BY_ID[f.rule.split(':')[0]].message}\n")
        for n in res.not_run:
            out.write(f"::error title=agent-checks not run::{n}\n")
        if not res.findings and not res.not_run:
            out.write(f"agent-checks: ok ({res.files} files, {res.lines} added lines)\n")
        return
    out.write(render_text(res))


def render_warnings(res: Result) -> str:
    if not res.warnings:
        return ""
    out = [f"agent-checks: {len(res.warnings)} warning{'s' if len(res.warnings) != 1 else ''} (not blocking):"]
    for f in res.warnings[:MAX_PER_RULE]:
        loc = f"{f.path}:{f.line}" if f.line else f.path
        out.append(f"  {loc}  {f.rule}" + (f"  {f.detail}" if f.detail else ""))
    if len(res.warnings) > MAX_PER_RULE:
        out.append(f"  ... and {len(res.warnings) - MAX_PER_RULE} more")
    return "\n".join(out) + "\n"


def render_not_run(res: Result) -> str:
    return "".join(f"agent-checks: NOT RUN, {n}\n" for n in res.not_run)


def render_text(res: Result, header: str | None = None, footer: str = FOOTER) -> str:
    if not res.findings:
        if res.not_run:
            return render_warnings(res) + render_not_run(res) + "agent-checks: not passed, part of the check did not run\n"
        extra = f", {len(res.allowed)} allowed by marker" if res.allowed else ""
        return render_warnings(res) + f"agent-checks: ok ({res.files} files, {res.lines} added lines{extra})\n"
    groups: dict[str, list[Finding]] = {}
    for f in res.findings:
        groups.setdefault(f.rule.split(":")[0], []).append(f)
    lines = [header or f"agent-checks: {len(res.findings)} problem{'s' if len(res.findings) != 1 else ''} in the lines this change adds.", ""]
    for rid, fs in groups.items():
        rule = R.BY_ID[rid]
        lines.append(f"{rid}: {rule.message}")
        for f in fs[:MAX_PER_RULE]:
            loc = f"{f.path}:{f.line}" if f.line else f.path
            sub = f.rule.split(":", 1)[1] + " " if ":" in f.rule else ""
            detail = f"  {sub}{f.detail}" if (f.detail or sub) else ""
            text = f"  | {f.text.strip()[:140]}" if f.text.strip() else ""
            lines.append(f"  {loc}{detail}{text}")
        if len(fs) > MAX_PER_RULE:
            lines.append(f"  ... and {len(fs) - MAX_PER_RULE} more")
        if rule.allowable and rule.kind in ("line", "ast", "lint", "smell"):
            lines.append("  " + R.ALLOW_HINT.format(id=rid))
        lines.append("")
    lines.append(footer)
    return render_warnings(res) + render_not_run(res) + "\n".join(lines) + "\n"


def _inside(root: Path, path: Path) -> set[str]:
    """The path relative to the repo, as a set, so the report file itself is not measured as a change."""
    p, r = path.resolve(), root.resolve()
    return {p.relative_to(r).as_posix()} if p.is_relative_to(r) else set()


def cmd_diffcover(a) -> int:
    root = gitdiff.toplevel(Path(a.dir))
    if root is None:
        print("agent-checks: not inside a git repository", file=sys.stderr)
        return 3
    report = Path(a.coverage)
    report = report if report.is_absolute() else Path(a.dir) / report
    rep = diffcover.parse_report(report)
    base = a.base or os.environ.get("AGENT_CHECKS_BASE") or None
    changes = gitdiff.worktree(root, gitdiff.merge_base(root, resolve_base(root, base)) if base else None)
    res = diffcover.measure(root, changes, rep, skip=_inside(root, report))
    sys.stdout.write(diffcover.render(res, a.fail_under, a.report_only, a.format))
    return 0 if a.report_only or res.percent >= a.fail_under else 1


def cmd_verify_record(a) -> int:
    path = Path(a.file)
    verdict = record.verify_file(path)
    sys.stdout.write(record.render(path, verdict, a.format))
    return 0 if verdict.ok else 1


def read_pr_body(a) -> str:
    if a.body == "-":
        return sys.stdin.read()
    if a.body:
        try:
            return Path(a.body).read_text(encoding="utf-8")
        except OSError as e:
            raise ValueError(f"cannot read {a.body}: {e.strerror or e}") from e
    event = os.environ.get("GITHUB_EVENT_PATH")
    if not event:
        raise ValueError("no PR body: pass --body FILE, or run on a pull_request event in GitHub Actions")
    try:
        payload = json.loads(Path(event).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ValueError(f"cannot read the event payload {event}: {e}") from e
    pr = payload.get("pull_request") if isinstance(payload, dict) else None
    if pr is None:
        raise ValueError(f"{event} is not a pull_request event; the change-record rule runs on pull requests")
    return pr.get("body") or ""


def cmd_change_record(a) -> int:
    body = read_pr_body(a)
    changed = None
    if a.base:
        root = gitdiff.toplevel(Path(a.dir))
        if root is None:
            print("agent-checks: not inside a git repository", file=sys.stderr)
            return 3
        ref = gitdiff.merge_base(root, resolve_base(root, a.base))
        changed = [c.path for c in gitdiff.worktree(root, ref)]
    rep = change_record.check(body, changed)
    sys.stdout.write(change_record.render(rep, a.format))
    return 0 if rep.ok else 1


# --- agent hooks ---


def cmd_hook(a) -> int:
    """Claude Code PostToolUse: check the file the tool just wrote. Exit 2 puts stderr in front of the agent; with
    warnings only, the advice goes back as additionalContext, since Claude Code shows nothing else from a hook that passed."""
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    ti = payload.get("tool_input") or {}
    target = ti.get("file_path") or ti.get("notebook_path")
    if not target:
        return 0
    path = Path(target)
    if not path.is_absolute():
        path = Path(payload.get("cwd") or ".") / path
    if not path.exists():
        return 0
    root = gitdiff.toplevel(path.parent)
    if root is None:
        return 0
    config = None
    if not (root / ".agent-checks.toml").is_file() and (config := _main_config(root)) is None:
        return 0  # opt-in per repo
    try:
        rel = str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return 0
    if _ignored(root, rel):
        return 0
    res = run_check(root, gitdiff.worktree(root, None, [rel]), config=config, tool_timeout=HOOK_TOOL_TIMEOUT_S)
    if not res.findings:
        _advise(rel, res.warnings, res.not_run)
        return 0
    sys.stderr.write(
        render_text(res, header=f"agent-checks found problems in lines you just wrote in {rel}. Fix them now, before moving on.", footer=HOOK_FOOTER)
    )
    return 2


def _main_config(root: Path) -> str | None:
    """The config on the local origin/main ref. A branch or checkout cut before the repo opted in is still the repo that did;
    this reads the object store only, no network."""
    p = subprocess.run(["git", "show", "refs/remotes/origin/main:.agent-checks.toml"], cwd=root, capture_output=True, check=False)
    return p.stdout.decode(errors="replace") if p.returncode == 0 else None


def _advise(rel: str, warnings: list[Finding], not_run: list[str]) -> None:
    """Test smells that only warn, and tools that did not run, as additionalContext: the one way a hook that passed reaches the agent."""
    smells = {m.id for m in testsmells.smells()}
    found = [f for f in warnings if f.rule in smells][:MAX_PER_RULE]
    lines = [f"agent-checks: NOT RUN on {rel}, {n}" for n in not_run]
    if found:
        lines.append(f"agent-checks advice on lines you just wrote in {rel} (not refused):")
        lines += [f"{rid}: {R.BY_ID[rid].message}" for rid in dict.fromkeys(f.rule for f in found)]
        lines += [f"  {f.path}:{f.line}  {f.rule}  | {f.text.strip()[:140]}" for f in found]
    if not lines:
        return
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "\n".join(lines)}}))


def _ignored(root: Path, rel: str) -> bool:
    return subprocess.run(["git", "check-ignore", "-q", rel], cwd=root, check=False).returncode == 0


# --- other commands ---


def cmd_install(a) -> int:
    return install.install(Path(a.dir), force=a.force, dry_run=a.dry_run, files_only=a.files_only)


def cmd_rules(a) -> int:
    if a.tests_json:
        print(json.dumps([asdict(m) for m in testsmells.smells()], indent=1))
        return 0
    if a.markdown:
        print("| Rule | Catches | Scope | Allow marker |\n|---|---|---|---|")
        for r in R.RULES:
            scope = "test files" if r.tests_only else ("whole change" if r.kind == "file" else "added lines")
            if r.skip_tests:
                scope += ", not tests"
            if r.paths:
                scope += ", Compose files"
            print(f"| `{r.id}` | {r.summary} | {scope} | {'yes' if r.allowable else 'no'} |")
        return 0
    for r in R.RULES:
        print(f"{r.id:22} {r.summary}")
    return 0


def cmd_bench(a) -> int:
    root = gitdiff.toplevel(Path(a.dir))
    if root is None:
        return 3
    shas = gitdiff.git(root, "rev-list", "--no-merges", f"-{a.n}", "HEAD").decode().split()
    times, lines, unrun = [], [], 0
    for sha in shas:
        t0 = time.perf_counter()
        changes, tmp = gitdiff.commit(root, sha)
        res = run_check(root, changes)
        shutil.rmtree(tmp, ignore_errors=True)
        times.append(1000 * (time.perf_counter() - t0))
        lines.append(res.lines)
        unrun += bool(res.not_run)
    if not times:
        return 0
    if unrun:
        print(f"agent-checks: bench: a tool did not run on {unrun} of {len(times)} commits; the timings are not of a whole check", file=sys.stderr)
        return 4
    s = sorted(times)
    p50, p95 = s[len(s) // 2], s[min(len(s) - 1, int(len(s) * 0.95))]
    print(
        f"{root.name}: {len(s)} commits, median {sorted(lines)[len(lines) // 2]} added lines; check p50 {p50:.0f} ms, p95 {p95:.0f} ms, max {s[-1]:.0f} ms (in-process, excludes interpreter start)"
    )
    return 0


def cmd_count(a) -> int:
    # One unreadable repo fails the run: skipping it would publish a count that is too low.
    total = 0
    for d in a.dirs:
        root = gitdiff.toplevel(Path(d)) if Path(d).is_dir() else None
        if root is None:
            print("agent-checks: count: a directory is not inside a git repository", file=sys.stderr)
            return 3
        res = run_check(root, gitdiff.all_files(root))
        if res.not_run:
            print(f"agent-checks: count: NOT RUN, {'; '.join(res.not_run)}", file=sys.stderr)
            return 3
        total += len(res.findings)
    text = json.dumps({"findings": total, "asOf": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}) + "\n"
    if not a.out:
        sys.stdout.write(text)
        return 0
    tmp = Path(a.out + ".tmp")
    tmp.write_text(text)
    tmp.replace(a.out)
    return 0


def cmd_candidates(a) -> int:
    rule_dir = Path(a.rule_dir)
    if not rule_dir.is_dir():
        print(f"agent-checks: {rule_dir} is not a directory", file=sys.stderr)
        return 3
    ids = candidates.candidate_ids(rule_dir)
    if not ids:
        print(f"agent-checks: no candidate rules (a *.yml with an id:) found in {rule_dir}", file=sys.stderr)
        return 3
    merged = {rid: candidates.RuleReplay(rid) for rid in ids}
    commits = 0
    for d in a.dirs:
        path = Path(d)
        if not path.is_dir():
            print(f"agent-checks: candidates: {d} is not a directory", file=sys.stderr)
            return 3
        root = gitdiff.toplevel(path)
        if root is None:
            print(f"agent-checks: candidates: {d} is not inside a git repository", file=sys.stderr)
            return 3
        try:
            per_repo, n = candidates.replay(root, rule_dir, a.n)
        except RuntimeError as e:
            print(f"agent-checks: {e}", file=sys.stderr)
            return 3
        commits += n
        for rid, rr in per_repo.items():
            merged[rid].count += rr.count
            for h in rr.hits:
                if len(merged[rid].hits) < candidates.MAX_EXAMPLES:
                    merged[rid].hits.append(f"{root.name}@{h}")
    sys.stdout.write(render_candidates(merged, commits, len(a.dirs), a.format))
    return 1 if any(rr.count for rr in merged.values()) else 0


def render_candidates(results: dict[str, candidates.RuleReplay], commits: int, repos: int, fmt: str) -> str:
    if fmt == "json":
        return (
            json.dumps(
                {
                    "commits": commits,
                    "repos": repos,
                    "rules": [{"id": rid, "falsePositives": rr.count, "examples": rr.hits} for rid, rr in results.items()],
                },
                indent=2,
            )
            + "\n"
        )
    lines = [f"agent-checks candidates: replayed {len(results)} rule(s) over {commits} commit(s) across {repos} repo(s).", ""]
    for rid, rr in results.items():
        if rr.count == 0:
            lines.append(f"{rid}: 0 false positives on history. Ready: move it from the candidate directory into the rule pack.")
        else:
            lines.append(f"{rid}: {rr.count} false positive{'s' if rr.count != 1 else ''} on history, stays hand-written:")
            lines += [f"  {h}" for h in rr.hits]
            if rr.count > len(rr.hits):
                lines.append(f"  ... and {rr.count - len(rr.hits)} more")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def cmd_doctor(a) -> int:
    from . import doctor

    return doctor.run()


if __name__ == "__main__":
    sys.exit(main())
