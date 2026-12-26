"""source-text-in-test refuses only what it can show: a source file of this repo, asserted on as text, never run or imported."""

import pytest

SOURCES = {
    "ship.py": "def ship():\n    return 1\n",
    "ship.go": "package a\n\nfunc Ship() int { return 1 }\n",
    "deploy.sh": "systemctl restart app\n",
    "src/a.ts": "export function f() { return 'retry' }\n",
    "web/box.js": "function render() {}\n",
    "app/src/main/kotlin/app/Reply.kt": "class Reply\n",
    "app/src/main/kotlin/app/App.kt": "class App\n",
    "Sources/App/Ship.swift": "struct Ship {}\n",
    "src/Ship.cs": "public class Ship { }\n",
    # Named like the files the good samples read, so those pass for the place they read from and not for a missing file.
    **{p: "x = 1\n" for p in ("src/sample.py", "web/client.ts", "src/gen.py", "src/bad.py", "src/sample.rs", "web/a.js")},
    **{p: "class Gen\n" for p in ("src/Gen.kt", "src/Gen.swift", "src/Gen.cs", "src/Sample.cs")},
    **{p: "package a\n" for p in ("gen.go", "want.go")},
    **{p: "true\n" for p in ("hook.sh", "hooks/pre-push.sh", "scripts/env.sh")},
}


def py(read, first="", args=""):
    return "tests/test_x.py", f"{first}def test_a({args}):\n    src = {read}\n    assert 'retry' in src\n"


def kt(read, check='assertTrue(src.contains("retry"))'):
    return "app/src/test/kotlin/XTest.kt", f"fun a() {{\n    val src = {read}\n    {check}\n}}\n"


def swift(read):
    return "Tests/AppTests/XTests.swift", f'func testA() throws {{\n    let src = {read}\n    XCTAssertTrue(src.contains("retry"))\n}}\n'


def cs(read, check='Assert.Contains("retry", src);'):
    return "tests/App.Tests/XTests.cs", f"[Fact]\npublic void A()\n{{\n    var src = {read};\n    {check}\n}}\n"


def go(read, extra=""):
    check = 'if !strings.Contains(string(src), "retry") {\n\t\tt.Fatal("no retry")\n\t}'
    return "x_test.go", f"func TestA(t *testing.T) {{\n\tsrc, _ := os.ReadFile({read})\n\t{check}\n{extra}}}\n"


def ts(read, first=""):
    return "src/x.test.ts", f"{first}test('a', () => {{\n  const src = {read}\n  expect(src).toContain('retry')\n}})\n"


def sh(text):
    return "tests/t.sh", text


REFUSED = [
    py("(ROOT / 'ship.py').read_text()"),
    py("open(os.path.join(HERE, 'ship.py')).read()"),
    ts("readFileSync('src/a.ts', 'utf8')"),
    kt('File("src/main/kotlin/app/Reply.kt").readText().substringAfter("A ->")', 'assertTrue(src.contains("throw e") && src.contains("retry"))'),
    kt('File(root, "App.kt").readText()', 'assertFalse(src.contains("wipe"))'),
    cs('File.ReadAllText(Repo("web", "box.js"))'),
    cs('File.ReadAllText(Repo("web", "box.js"))', 'Assert.DoesNotContain("Unreachable", src);'),
    cs('File.ReadAllText(Path.Combine(Root, "src", "Ship.cs"))'),
    swift('try String(contentsOfFile: "Sources/App/Ship.swift")'),
    go('"ship.go"'),
    sh('grep -q "restart" "$ROOT/deploy.sh"\n'),
    sh('! grep -q "rm -rf" "$ROOT/deploy.sh" || fail "deletes"\n'),
    sh('if grep -q "npm ci" "$ROOT/deploy.sh"; then fail "installs again"; fi\n'),
    # Naming the file in a message, a title or a second read runs nothing.
    sh('  grep -q "setsid" "$ROOT/deploy.sh" || fail "deploy.sh detaches"\ngrep -q "restart" "$ROOT/deploy.sh" || fail "deploy.sh restarts"\n'),
    ("src/x.test.ts", "test('a.ts keeps retry', () => {\n  const src = readFileSync('src/a.ts', 'utf8')\n  expect(src).toContain('retry')\n})\n"),
]

# A name one test assigns from a scratch place is not the folder of the same name in another test's path.
REFUSED.append(
    (
        "tests/test_two.py",
        "def test_b(tmp_path):\n    src = tmp_path / 'a.txt'\n\n\ndef test_a():\n    body = open('src/gen.py').read()\n    assert 'retry' in body\n",
    )
)

# A `cd` into a scratch place moves only the lines below it, and not out of a subshell.
REFUSED.append(sh('(cd "$tmp" && git init -q)\ngrep -q "retry" hooks/pre-push.sh || fail "x"\n'))
REFUSED.append(sh('out=$(cd "$tmp" && ls)\ngrep -q "retry" hooks/pre-push.sh || fail "x"\n'))
REFUSED.append(sh('grep -q "retry" hooks/pre-push.sh || fail "x"\ncd "$TMP"\n'))

# Inside a block or a function the grep is indented, and a Go test may search a copy of what it read.
REFUSED.append(sh('if true; then\n  grep -q "restart" "$ROOT/deploy.sh" || fail "lost"\nfi\n'))
REFUSED.append(sh('check() {\n    ! grep -q "rm -rf" "$ROOT/deploy.sh"\n}\n'))
REFUSED.append(sh('for f in a; do\n\tgrep -q "restart" "$ROOT/deploy.sh" || { echo "lost"; exit 1; }\ndone\n'))
for _copy, _text in (("string(src)", "s"), ("strings.ToLower(string(src))", "s"), ("strings.TrimSpace(string(src))", "s")):
    REFUSED.append(
        (
            "x_test.go",
            'func TestA(t *testing.T) {\n\tsrc, _ := os.ReadFile("ship.go")\n\ts := ' + _copy + '\n\tif !strings.Contains(s, "retry") {\n\t\tt.Fatal("no retry")\n\t}\n}\n',
        )
    )

# Made or sample text: what the code wrote, or a file kept for the test. Nothing to say about these.
MADE = [
    py('(FIXTURES / "sample.py").read_text()'),
    py('(GOLDEN_DIR / "client.ts").read_text()'),
    py('(OUT / "gen.py").read_text()'),
    py('open(os.path.join(tmp, "hook.sh")).read()'),
    py('Path(tmp_path / "bad.py").read_text()', args="tmp_path"),
    py('open(os.path.join(d, "ship.py")).read()', first="d = tempfile.mkdtemp()\n"),
    kt('File(tempDir, "Gen.kt").readText()'),
    kt('Files.readString(tempDir.resolve("Gen.kt"))'),
    kt('File("src/test/resources/Gen.kt").readText()'),
    swift('try String(contentsOf: tmp.appendingPathComponent("Gen.swift"))'),
    cs('File.ReadAllText(Path.Combine(tempDir, "Gen.cs"))'),
    cs('File.ReadAllText("Fixtures/Sample.cs")'),
    go('filepath.Join(t.TempDir(), "gen.go")'),
    go('"testdata/want.go"'),
    go('filepath.Join(dir, "ship.go")', extra="}\n\nfunc setup(t *testing.T) {\n\tdir := t.TempDir()\n"),
    ts("readFileSync('dist/a.js', 'utf8')"),
    ts("readFileSync(join(outDir, 'a.js'), 'utf8')"),
    ("tests/a.rs", '#[test]\nfn a() {\n    let src = include_str!("fixtures/sample.rs");\n    assert!(src.contains("retry"));\n}\n'),
    sh('grep -q "PATH" out/env.sh\n'),
    sh('root=$(mktemp -d)\ngrep -q "retry" "$root/hooks/pre-push.sh"\n'),
    # A made folder held on the test's own object.
    py('open(os.path.join(self.d, "tools", "ship.py")).read()', first="self.d = tempfile.mkdtemp()\n"),
    ts("readFileSync(join(this.dir, 'src', 'a.ts'), 'utf8')", first="this.dir = mkdtempSync('x-')\n"),
    (
        "app/src/test/kotlin/YTest.kt",
        'val work = 0\nfun a() {\n    this.work = createTempDirectory()\n    val src = File(this.work, "src/Gen.kt").readText()\n    assertTrue(src.contains("retry"))\n}\n',
    ),
]

# Looks like it, but one of the three cannot be shown.
# Text the shell only quotes or escapes is fixed text.
REFUSED.append(sh('grep -q -- \'--log "$LOG"\' "$ROOT/deploy.sh" || fail "x"\n'))
REFUSED.append(sh('grep -q "\\$HOME/bin" "$ROOT/deploy.sh" || fail "x"\n'))
REFUSED.append(sh('grep -q "restart$" "$ROOT/deploy.sh" || fail "x"\n'))

# A run-time value in a file name is not a run-time pattern, and an indented line refuses on any `||` after another command.
REFUSED.append(sh('grep -q "retry" "$ROOT/deploy.sh" "$ROOT/deploy.sh" || fail "x"\n'))
REFUSED.append(sh('grep -q -m 1 -e "retry" "$ROOT/deploy.sh" || fail "x"\n'))
REFUSED.append(sh('f() {\n  x=1; grep -q "retry" "$ROOT/deploy.sh" || echo no\n}\n'))

UNSURE = [
    sh('grep -q -e "$1" "$ROOT/deploy.sh" || fail "x"\n'),
    sh('grep -qF -- "$1" "$ROOT/deploy.sh" || fail "x"\n'),
    # The searched text is made at run time: a check between two places.
    sh('for m in a_total b_total; do\n  grep -q "\\"$m\\"" "$ROOT/deploy.sh" || fail "$m"\ndone\n'),
    sh('has() {\n  grep -q "$1" "$ROOT/deploy.sh" || fail "x"\n}\n'),
    py("open('gone.py').read()"),
    py("inspect.getsource(ship)", first="from ship import ship\n"),
    py("open('ship.py').read()", first="import ship\n"),
    ts("readFileSync('src/a.ts', 'utf8')", first="import { f } from './a'\n"),
    go('"ship.go"', extra="\tif Ship() != 1 {\n\t\tt.Fatal()\n\t}\n"),
    sh('bash "$ROOT/deploy.sh" --dry-run\ngrep -q "restart" "$ROOT/deploy.sh"\n'),
    sh('grep -q "restart" "$ROOT/deploy.sh" && mode=restart\n'),
    sh('S="$ROOT/deploy.sh"\n"$S" --dry-run\ngrep -q "restart" "$ROOT/deploy.sh"\n'),
    sh('. "$ROOT/deploy.sh"\ngrep -q "restart" "$ROOT/deploy.sh"\n'),
    py("open('ship.py').read()", first="subprocess.run(\n    [sys.executable,\n     'ship.py'])\n"),
    # A bare file name under a folder the test chose may be what the code wrote there.
    ts("readFileSync(`${dir}/a.ts`, 'utf8')", first="const dir = codemod()\n"),
    ts("readFileSync(join(dir, 'a.ts'), 'utf8')", first="const dir = makeProject()\n"),
    kt('File(dir, "Gen.kt").readText()'),
    py('open(Path(project) / "gen.py").read()'),
    cs('File.ReadAllText(Path.Combine(ws.Root, "Gen.cs"))'),
    sh('cd "$(mktemp -d)"\ngrep -q "retry" hooks/pre-push.sh\n'),
    # An indented grep with no spelled-out failure may be a predicate its caller reads.
    sh('has_restart() {\n  grep -q "restart" "$ROOT/deploy.sh"\n}\n'),
    sh('has_restart() {\n  grep -q "restart" "$ROOT/deploy.sh" || return 1\n}\n'),
]


def hits(repo, path, text):
    for name, body in SOURCES.items():
        repo.write(name, body)
    repo.commit("sources")
    repo.write(path, text)
    repo.git("add", "-A")
    return ["source-text-in-test" in repo.rules("--staged", key=key) for key in ("findings", "warnings")]


@pytest.mark.parametrize("path,text", REFUSED)
def test_refused(repo, path, text):
    assert hits(repo, path, text) == [True, False], text


@pytest.mark.parametrize("path,text", MADE)
def test_made_or_sample_text_passes(repo, path, text):
    assert hits(repo, path, text) == [False, False], text


@pytest.mark.parametrize("path,text", UNSURE)
def test_warns_when_it_cannot_show_all_three(repo, path, text):
    assert hits(repo, path, text) == [False, True], text


def test_a_marker_with_a_reason_lets_one_through(repo):
    text = '# agent-checks: allow source-text-in-test -- the installer cannot run here\ngrep -q "restart" "$ROOT/deploy.sh" || fail "x"\n'
    assert hits(repo, "tests/t.sh", text) == [False, False]
