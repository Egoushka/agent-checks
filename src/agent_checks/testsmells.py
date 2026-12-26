"""Smells of a new test, read from data/test-smells.toml: the added lines of test files only, so a test written before never blocks."""

from __future__ import annotations

import re
import subprocess
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

DATA = Path(__file__).parent / "data" / "test-smells.toml"

LOOP = {
    "python": re.compile(r"^\s*(async\s+)?(for|while)\b"),
    "shell": re.compile(r"^\s*(for|while|until)\b|[;&|]\s*(for|while|until)\s"),
    "rust": re.compile(r"(^|[{;])\s*('\w+:\s*)?(for|while|loop)\b"),
}
LOOP_DEFAULT = re.compile(r"(^|[{;])\s*(for|foreach|while|do)\b")
RUST_TESTS = re.compile(r"^\s*#\[cfg\((all\()?test\b")
PY_DEF = re.compile(r"\s*(?:async\s+)?def\s+(\w+)")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_]\w*)\1")
ASSIGN = re.compile(r"\b([A-Za-z_]\w*)(?:\s*,\s*\w+|\s*:\s*[\w.<>?\[\]]+)?\s*:?=(?!=)([^;]*)")
LITERAL = re.compile(r"""["'`]([^"'`]*)["'`]""")
SOURCE = re.compile(r"\.(py|rs|ts|tsx|js|mjs|cs|go|sh|css|scss|kt|kts|java|swift)$")
IMPORT = re.compile(r"""^\s*(import|from|using|use|mod)\b|\b(require|import|import_module)\s*\(|\bfrom\s+["']|spec_from_file_location|SourceFileLoader""")
# A word that starts a program on a file. Not the extension of one: the `sh` in deploy.sh runs nothing.
RUNNER = re.compile(
    r"(?<![.\w/-])(bash|sh|zsh|dash|python3?|node|bun|deno|tsx|pwsh|source|exec|env|timeout|subprocess|Popen|spawn|spawnSync|execFile|execFileSync"
    r"|check_output|check_call|run_path)(?![\w.-])|\brun\s*\("
)
COMMENT = ("#", "//", "/*", "*")
DECLARES = re.compile(r"\b(?:class|func|fun|fn|object|interface|struct|record|enum|trait|protocol|actor|type|mod)\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)")
INTERP = re.compile(r"\$\{?([A-Za-z_]\w*)|\{([A-Za-z_]\w*)[.}]")
OPERAND = re.compile(r"(?<![\w.])[A-Za-z_]\w*(?:\.\w+)*")
# What a bare file name may hang under and still be a file of this repo: the repo's root, or the test file's own place.
ROOTS = {"root", "repo", "repo_root", "reporoot", "top", "here", "src", "__dirname", "__file__"}  # compared in lower case
WORDS = {"await", "new", "try", "return", "import"}
CD = re.compile(r"(?:^|[;&|]\s*)(cd)\s")
# Languages where a test reaches a file's code by name, with no line that names the file.
BY_NAME = {"kotlin": (".kt", ".java"), "java": (".kt", ".java"), "swift": (".swift",), "csharp": (".cs",), "go": (".go",), "rust": (".rs",)}
# One shell token (escape, quoted string, plain run), and a value the shell puts into one.
SHELL_TOKEN = re.compile(r"""\\.|'[^']*'|"(?:\\.|[^"\\])*"|[^\\'"]+""")
SHELL_WORD = re.compile(r"""(?:\\.|'[^']*'|"(?:\\.|[^"\\])*"|[^\s\\'"]+)+""")
SHELL_VALUE = re.compile(r"(?<!\\)\$[\w{(]")


@dataclass(frozen=True)
class Smell:
    id: str
    summary: str
    message: str
    severity: str = "warn"
    min_wait_ms: int = 0
    loop_ok: bool = False
    stub_ok: bool = False
    unless: str | None = None
    unless_file: str | None = None
    patterns: dict[str, list[str]] = field(default_factory=dict)
    reads: dict[str, list[str]] = field(default_factory=dict)
    asserts: dict[str, list[str]] = field(default_factory=dict)
    copies: dict[str, list[str]] = field(default_factory=dict)
    repo_source: bool = False
    unless_read: str | None = None
    asserting: str | None = None


class Repo:
    """The repo's files, listed only when a smell has to look one up."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self._files: list[str] | None = None

    def find(self, suffix: str) -> list[str]:
        if self._files is None:
            cmd = ["git", "-C", str(self.root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
            self._files = subprocess.run(cmd, capture_output=True, text=True, errors="replace", check=False).stdout.split("\0")
        return [f for f in self._files if f == suffix or f.endswith("/" + suffix)]

    def read(self, path: str) -> str:
        try:
            return (self.root / path).read_text(errors="replace")
        except OSError:
            return ""


@cache
def smells() -> tuple[Smell, ...]:
    return tuple(Smell(**m) for m in tomllib.loads(DATA.read_text())["smell"])


@cache
def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern)


def data_spans(lines: list[str], lang: str) -> list[list[tuple[int, int]]]:
    """Per line, the column ranges that are string or comment text. A plain quote ends with its line, so one misread literal
    cannot hide the rest of the file. In a shell script double quotes still run commands, so only heredocs, '…' and comments count."""
    out: list[list[tuple[int, int]]] = []
    closer = ""  # what ends the literal that is open across lines
    heredoc = ""
    for text in lines:
        spans: list[tuple[int, int]] = []
        if heredoc:
            out.append([(0, len(text))])
            if text.strip() == heredoc:
                heredoc = ""
            continue
        i = 0
        while i < len(text):
            if closer:
                end = text.find(closer, i)
                stop = len(text) if end < 0 else end + len(closer)
                spans.append((i, stop))
                if end < 0:
                    break
                closer, i = "", stop
                continue
            opened = _opens(text, i, lang)
            if opened is None:
                i += 1
                continue
            start, closes, multiline = opened
            end = _close(text, start, closes)
            if end < 0:
                spans.append((i, len(text)))
                closer = closes if multiline else ""
                break
            spans.append((i, end))
            i = end
        out.append(spans)
        if lang == "shell" and (m := HEREDOC.search(text)) and not _inside(spans, m.start()):
            heredoc = m.group(2)
    return out


def _opens(text: str, i: int, lang: str) -> tuple[int, str, bool] | None:
    """(where the content starts, what closes it, may it cross lines) when a literal or comment opens at `i`."""
    two, ch = text[i : i + 2], text[i]
    if lang in ("python", "shell") and ch == "#" and (i == 0 or text[i - 1].isspace()):
        return len(text), "\n", False
    if lang not in ("python", "shell"):
        if two == "//":
            return len(text), "\n", False
        if two == "/*":
            return i + 2, "*/", True
    if lang == "python" and text[i : i + 3] in ('"""', "'''"):
        return i + 3, text[i : i + 3], True
    if lang == "rust":
        if (m := re.match(r'r(#*)"', text[i:])) and not text[max(0, i - 1) : i].isidentifier():
            return i + m.end(), '"' + m.group(1), True
        if ch == "'":
            return None
        return (i + 1, '"', True) if ch == '"' else None
    if lang == "shell":
        return (i + 1, "'", True) if ch == "'" and text.count('"', 0, i) % 2 == 0 else None
    if ch == "`" and lang in ("ts", "js", "go"):
        return i + 1, "`", True
    return (i + 1, ch, False) if ch in "\"'" else None


def _close(text: str, start: int, closes: str) -> int:
    i = start
    while i < len(text):
        if text[i] == "\\" and len(closes) == 1:
            i += 2
            continue
        if text.startswith(closes, i):
            return i + len(closes)
        i += 1
    return -1


def _inside(spans: list[tuple[int, int]], col: int) -> bool:
    return any(a <= col < b for a, b in spans)


def _in_loop(lines: list[str], n: int, lang: str) -> bool:
    """Line `n` (1-based) sits in the body of a loop, judged by indentation."""
    loop = LOOP.get(lang, LOOP_DEFAULT)
    text = lines[n - 1]
    if loop.search(text):
        return True
    depth = len(text) - len(text.lstrip())
    for above in reversed(lines[max(0, n - 41) : n - 1]):
        if not above.strip():
            continue
        d = len(above) - len(above.lstrip())
        if d < depth:
            if loop.search(above):
                return True
            depth = d
            if d == 0:
                return False
    return False


def _in_stub(lines: list[str], n: int, lang: str) -> bool:
    """Line `n` belongs to a function defined inside a test function."""
    if lang != "python":
        return False
    depth = len(lines[n - 1]) - len(lines[n - 1].lstrip())
    owners = []
    for above in reversed(lines[: n - 1]):
        d = len(above) - len(above.lstrip())
        if above.strip() and d < depth:
            depth = d
            if m := PY_DEF.match(above):
                owners.append(m.group(1))
            if d == 0:
                break
    return len(owners) > 1 and not owners[0].startswith("test")


def _short(m: re.Match[str], limit_ms: int) -> bool:
    g = m.groupdict()
    if g.get("ms"):
        return float(g["ms"].replace("_", "")) < limit_ms
    if g.get("s"):
        return float(g["s"].rstrip(".") or 0) * 1000 < limit_ms
    return False


def _command_start(m: re.Match[str], text: str) -> int:
    """Where the matched code begins: a pattern may start on the separator or space before it."""
    s = m.group(0)
    return m.start() + len(s) - len(s.lstrip(" \t;&|("))


def scan(lines: list[str], added: list[int], lang: str, is_test: bool, repo: Repo | None = None) -> list[tuple[str, int, bool]]:
    """[(smell id, line, sure)] for the added lines of one file. Not sure: the smell could not show its whole case, so it only warns."""
    first = 1
    if not is_test:
        if lang != "rust":
            return []
        first = next((k for k, t in enumerate(lines, 1) if RUST_TESTS.search(t)), 0)
        if not first:
            return []
    todo = [n for n in added if first <= n <= len(lines)]
    if not todo:
        return []
    spans = data_spans(lines, lang)
    out = []
    whole = "\n".join(lines)
    for smell in smells():
        if smell.unless_file and _rx(smell.unless_file).search(whole):
            continue
        pats = [_rx(p) for p in smell.patterns.get(lang, [])]
        scratch = _scratch(smell, lines, lang)
        names = _names(smell, lines, spans, lang, scratch)
        asserts = [(x, _rx(p.replace("{name}", re.escape(x)))) for x in names for p in smell.asserts.get(lang, [])]
        reading = _read_lines(smell, lines, lang) if smell.repo_source else set()
        touched: dict[str, bool] = {}
        for n in todo:
            text = lines[n - 1]
            if smell.unless and _rx(smell.unless).search(text):
                continue
            # The first pattern that matches decides: the ones after it are the looser forms of the same call.
            m = next((m for p in pats if (m := p.search(text)) and not _inside(spans[n - 1], _command_start(m, text))), None)
            hit = (
                m and not _short(m, smell.min_wait_ms) and not (smell.loop_ok and _in_loop(lines, n, lang)) and not (smell.stub_ok and _in_stub(lines, n, lang))
            )
            # What each matched read names: the path on the line itself, or on the line that bound the asserted name.
            read = []
            if hit:
                named = m.groupdict().get("read") or text
                if not scratch(named):
                    asserted = not smell.asserting or bool(_rx(smell.asserting).search(text))
                    read.append((named, asserted and not (lang == "shell" and "read" in m.groupdict() and _computed(text[m.start() :]))))
            for x, p in asserts:
                if x in text and (a := p.search(text)) and not _inside(spans[n - 1], a.start()) and (k := _bound(lines, n, x)) in names[x]:
                    read.append((names[x][k], True))
            if not read:
                continue
            sure = not smell.repo_source or any(ok and _only_read(named, lines, spans, lang, reading, repo, smell, touched, n) for named, ok in read)
            out.append((smell.id, n, sure))
    return out


def _computed(command: str) -> bool:
    """The grep searches for text made at run time (`"$m"`): a check between two places, not a copy of the source."""
    return any(token[0] not in "'\\" and SHELL_VALUE.search(token) for token in SHELL_TOKEN.findall(_needle(command)))


def _needle(command: str) -> str:
    """The word grep searches for: the first after its options, or the one after -e."""
    words = iter(SHELL_WORD.findall(command[command.index("grep") + 4 :]))
    for word in words:
        if word == "--" or (word.startswith("-") and not word.startswith("--") and word.endswith("e")):
            return next(words, "")
        if not word.startswith("-"):
            return word
        if not word.startswith("--") and word[-1] in "mABC":
            next(words, "")
    return ""


def _code(named: str) -> str:
    """The code of a read: each string literal gives way to the names it interpolates."""
    return LITERAL.sub(lambda m: " ".join(f"${a or b}" for a, b in INTERP.findall(m.group(1))), named)


def _scratch(smell: Smell, lines: list[str], lang: str) -> Callable[[str], bool]:
    """Whether a read is of made or sample text: it names one of the definition's places, or a name this file assigns from one."""
    if not smell.unless_read:
        return lambda named: False
    place = _rx(smell.unless_read)
    made = sorted({a.group(1) for text in lines for a in ASSIGN.finditer(text) if place.search(a.group(2))})
    if not made:
        return lambda named: bool(place.search(named))
    # A name counts as code, never as a folder in a path: `src = tmp_path / "a"` says nothing about "src/app.py". A shell uses one as $name.
    held = _rx((r"\$\{?" if lang == "shell" else r"(?<![\w.])(?:(?:self|this|cls)\.)?\$?") + rf"(?:{'|'.join(made)})\b")
    return lambda named: bool(place.search(named) or held.search(named if lang == "shell" else _code(named)))


def _anchored(named: str) -> bool:
    """A bare file name is this repo's only when nothing but a root stands before it: `join(dir, "a.ts")` may be what a test made."""
    if "/" in _path(named):
        return True  # a folder of the repo is spelled out
    value = named[named.find("=") + 1 :]
    file = next((m for m in LITERAL.finditer(value) if SOURCE.search(m.group(1))), None)
    before, literal = (value[: file.start()], file.group(1)) if file else ("", value.strip().strip("\"'"))
    if any((a or b).lower() not in ROOTS for a, b in INTERP.findall(literal)):
        return False
    for m in OPERAND.finditer(LITERAL.sub(" ", before)):
        head = m.group(0).split(".")[0]
        follows = LITERAL.sub(" ", before)[m.end() :].lstrip()[:1]
        if follows not in ("(", ":") and head.lower() not in ROOTS and head not in WORDS and head != "_":
            return False
    return True


def _names(smell: Smell, lines: list[str], spans: list[list[tuple[int, int]]], lang: str, scratch: Callable[[str], bool]) -> dict[str, dict[int, str]]:
    """{name: {line that binds it to the text of a source file: what follows the name there}}."""
    found: dict[str, dict[int, str]] = {}
    for p in smell.reads.get(lang, []):
        for k, text in enumerate(lines, 1):
            if (m := _rx(p).search(text)) and not _inside(spans[k - 1], m.start()):
                named = text[m.end("name") :]
                if not scratch(named):
                    found.setdefault(m.group("name"), {})[k] = named
    if smell.copies.get(lang):
        _add_copies(smell.copies[lang], lines, spans, found)
    return found


def _add_copies(copies: list[str], lines: list[str], spans: list[list[tuple[int, int]]], found: dict[str, dict[int, str]]) -> None:
    """A line that makes a new name from a held text holds it too. In line order, so a copy of a copy counts."""
    for k, text in enumerate(lines, 1):
        for x in [x for x in found if x in text]:
            for p in copies:
                m = _rx(p.replace("{name}", re.escape(x))).search(text)
                if m and not _inside(spans[k - 1], m.start()) and (j := _bound(lines, k - 1, x)) in found[x]:
                    found.setdefault(m.group("name"), {})[k] = found[x][j]


def _read_lines(smell: Smell, lines: list[str], lang: str) -> set[int]:
    pats = [_rx(p) for p in [*smell.reads.get(lang, []), *smell.patterns.get(lang, [])]]
    return {k for k, text in enumerate(lines, 1) if any(p.search(text) for p in pats)}


def _path(named: str) -> str:
    """The repo-relative tail of the source file a read names: `join(root, "tools", "a.py")` gives tools/a.py. "" when there is none."""
    parts = LITERAL.findall(named) or [named.strip()]
    end = next((i for i, part in enumerate(parts) if SOURCE.search(part)), None)
    if end is None:
        return ""
    steps = [s for part in parts[: end + 1] for s in part.strip("\"' ").split("/")]
    return "/".join(s for s in steps if s not in ("", ".", "..") and not s.startswith("$"))


def _runs(name: str, lines: list[str], lang: str, reading: set[int]) -> bool:
    """A line of the test imports the file `name`, or starts it: by its path, or through a name assigned from it."""
    rest = [(k, text) for k, text in enumerate(lines, 1) if k not in reading and not text.lstrip().startswith(COMMENT)]
    held = sorted({a.group(1) for _, text in rest for a in ASSIGN.finditer(text) if name in a.group(2)})
    mention = _rx("|".join([re.escape(name), *(rf"\b{v}\b" for v in held)]))
    stem = _rx(rf"\b{re.escape(Path(name).stem)}\b")
    command = None
    if lang == "shell":
        paths = [rf"(?:\$\{{?\w+\}}?/|\./|(?:[\w.-]+/)+){re.escape(name)}(?![\w.-])", *(rf"\$\{{?{v}\}}?(?![\w/])" for v in held)]
        head = r"(?:^\s*|[;&|(]\s*|\b(?:if|then|do|else)\s+(?:!\s+)?|^\s*!\s+)(?:\w+=\S*\s+)*(?:\.\s+)?"
        command = _rx(rf"""{head}"?(?:{"|".join(paths)})|(?:^\s*|[;&|]\s*)\.\s+"?\S*{re.escape(name)}""")
    for k, text in rest:
        if (IMPORT.search(text) and stem.search(text)) or (command and command.search(text)):
            return True
        # A call often spans lines: its runner may sit up to two lines above the file's name.
        if mention.search(text) and RUNNER.search(" ".join(lines[max(0, k - 3) : k])):
            return True
    return False


def _touches(target: str, lines: list[str], spans: list[list[tuple[int, int]]], lang: str, reading: set[int], repo: Repo) -> bool:
    """The test runs or imports `target`, or calls what it declares."""
    if _runs(Path(target).name, lines, lang, reading):
        return True
    if Path(target).suffix not in BY_NAME.get(lang, ()):
        return False
    declared = sorted({m.group(1) for m in DECLARES.finditer(repo.read(target))})
    if not declared:
        return False
    calls = _rx(rf"\b(?:{'|'.join(declared)})\s*(?:\(|\.|::|<|\{{)")
    return any(
        k not in reading and not text.lstrip().startswith(COMMENT) and any(not _inside(spans[k - 1], m.start()) for m in calls.finditer(text))
        for k, text in enumerate(lines, 1)
    )


def _left_for(lines: list[str], place: re.Pattern[str]) -> bool:
    """One of these shell lines moves the script itself into a scratch place: a `cd` inside `(...)` or `$(...)` ends with it."""
    return any(place.search(text) and any(text.count("(", 0, m.start(1)) <= text.count(")", 0, m.start(1)) for m in CD.finditer(text)) for text in lines)


def _only_read(
    named: str,
    lines: list[str],
    spans: list[list[tuple[int, int]]],
    lang: str,
    reading: set[int],
    repo: Repo | None,
    smell: Smell,
    touched: dict[str, bool],
    n: int,
) -> bool:
    """The read names a source file of this repo, and the test neither runs, imports nor calls into it. `touched` keeps each file's answer."""
    path = _path(named)
    if not (repo and path and _anchored(named)):
        return False
    place = _rx(smell.unless_read) if smell.unless_read else None
    # After `cd` into a scratch place, a relative path is a file the test made there.
    if lang == "shell" and place and not named.lstrip("\"'").startswith("$") and _left_for(lines[:n], place):
        return False
    targets = [t for t in repo.find(path) if not (place and place.search(t))]
    for target in targets:
        if target not in touched:
            touched[target] = _touches(target, lines, spans, lang, reading, repo)
        if touched[target]:
            return False
    return bool(targets)


def _bound(lines: list[str], n: int, name: str) -> int:
    """The nearest line above `n` that binds `name`, so a name reused in another test is not mistaken for this one."""
    binds = _rx(
        rf"\b{re.escape(name)}\s*(:[^=]*)?=[^=]|\b(for|as)\s+(\w+,\s*)*{re.escape(name)}\b|[(,]\s*{re.escape(name)}\s*[,)]\s*(=>|=[^=])|\b{re.escape(name)}\s*,\s*\w+\s*:?=[^=]"
    )
    return next((k for k in range(n, 0, -1) if binds.search(lines[k - 1])), 0)
