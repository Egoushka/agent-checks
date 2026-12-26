"""Each case: a file and its content; `bad` must raise the rule, `good` (the fix) must not."""

import pytest

CASES = [
    # rule, path, bad, good
    (
        "skip-test",
        "tests/FooTests.cs",
        '[Fact(Skip = "flaky")]\npublic void A() { Assert.Equal(1, F()); }\n',
        "[Fact]\npublic void A() { Assert.Equal(1, F()); }\n",
    ),
    ("skip-test", "src/test/FooTest.kt", "@Disabled\n@Test fun a() { assertEquals(1, f()) }\n", "@Test fun a() { assertEquals(1, f()) }\n"),
    ("skip-test", "tests/test_a.py", "@pytest.mark.skip\ndef test_a():\n    assert f() == 1\n", "def test_a():\n    assert f() == 1\n"),
    ("skip-test", "src/a.test.ts", "it.skip('a', () => { expect(f()).toBe(1) })\n", "it('a', () => { expect(f()).toBe(1) })\n"),
    ("focused-test", "src/a.test.ts", "it.only('a', () => { expect(f()).toBe(1) })\n", "it('a', () => { expect(f()).toBe(1) })\n"),
    ("sleep-in-test", "tests/t.sh", "run_it &\nsleep 2\n[ -f done ]\n", "run_it &\nfor _ in 1 2 3; do\n  [ -f done ] && break\n  sleep 0.2\ndone\n"),
    ("sleep-in-test", "tests/t.sh", "sleep 1; [ -f done ]\n", "cat > stub <<'EOF'\nsleep 5\nEOF\n"),
    (
        "sleep-in-test",
        "src/a.rs",
        "fn f() {}\n#[cfg(test)]\nmod tests {\n    #[test]\n    fn a() { std::thread::sleep(Duration::from_millis(500)); assert!(f()); }\n}\n",
        "fn f() { std::thread::sleep(Duration::from_millis(500)); }\n#[cfg(test)]\nmod tests {\n    #[test]\n    fn a() { assert!(f()); }\n}\n",
    ),
    (
        "sleep-in-test",
        "src/a.test.ts",
        "test('a', async () => { await new Promise((r) => setTimeout(r, 500)); expect(f()).toBe(1) })\n",
        "test('a', async () => { while (!met()) await new Promise((r) => setTimeout(r, 500)); expect(f()).toBe(1) })\n",
    ),
    ("sleep-in-test", "tests/test_a.py", "def test_a():\n    time.sleep(0.5)\n    assert f()\n", "def test_a():\n    x = 'time.sleep(5)'\n    assert f(x)\n"),
    (
        "sleep-in-test",
        "tests/test_a.py",
        "def test_a():\n    start()\n    time.sleep(1)\n    assert f()\n",
        "def test_a():\n    def slow():\n        time.sleep(1)\n    assert f(slow)\n",
    ),
    (
        "sleep-in-test",
        "tests/a.rs",
        "#[tokio::test]\nasync fn a() { sleep(Duration::from_secs(2)).await; assert!(f()); }\n",
        "#[tokio::test(start_paused = true)]\nasync fn a() { sleep(Duration::from_secs(2)).await; assert!(f()); }\n",
    ),
    ("live-network-in-test", "tests/t.sh", "curl -s https://api.github.com/x | grep -q ok\n", "curl -s http://127.0.0.1:8080/x | grep -q ok\n"),
    (
        "live-network-in-test",
        "tests/test_a.py",
        "def test_a():\n    assert urlopen('https://api.github.com')\n",
        "def test_a():\n    assert parse('https://api.github.com')\n",
    ),
    ("repo-scan-in-test", "tests/test_a.py", "def test_a():\n    assert list(os.walk(ROOT))\n", "def test_a(tmp_path):\n    assert list(os.walk(tmp_path))\n"),
    ("repo-scan-in-test", "tests/t.sh", 'n=$(find "$ROOT" -name "*.sh" | wc -l)\n[ "$n" -gt 0 ]\n', 'n=$(find "$tmp" -name "*.sh" | wc -l)\n[ "$n" -gt 0 ]\n'),
    (
        "source-text-in-test",
        "tests/test_a.py",
        "def test_a():\n    src = open(os.path.join(HERE, 'ship.py')).read()\n    assert 'retry' in src\n",
        "def test_a():\n    out = open(os.path.join(tmp, 'report.txt')).read()\n    assert 'retry' in out\n",
    ),
    (
        "source-text-in-test",
        "src/a.test.ts",
        "const src = readFileSync('src/a.ts', 'utf8')\ntest('a', () => { expect(src).toContain('retry') })\n",
        "import { f } from './a'\ntest('a', () => { expect(f()).toContain('retry') })\n",
    ),
    (
        "source-text-in-test",
        "tests/test_b.py",
        "def test_a():\n    s = open('ship.py').read()\n    assert 'retry' in s\n",
        "def test_a():\n    s = open('ship.py').read()\n    assert parse(s) == 1\n\n\ndef test_b():\n    s = f()\n    assert 'retry' in s\n",
    ),
    ("source-text-in-test", "tests/t.sh", 'grep -q "restart" "$ROOT/deploy.sh"\n', 'bash "$ROOT/deploy.sh" | grep -q "restart"\n'),
    (
        "source-text-in-test",
        "tests/test_c.py",
        "def test_a():\n    src = (ROOT / 'ship.py').read_text()\n    assert 'retry' in src\n",
        "def test_a(tmp_path):\n    out = (tmp_path / 'gen.py').read_text()\n    assert 'retry' in out\n",
    ),
    (
        "source-text-in-test",
        "app/src/test/kotlin/ShipTest.kt",
        'fun a() {\n    val src = File("src/main/kotlin/Ship.kt").readText()\n    assertTrue(src.contains("retry"))\n}\n',
        'fun a() {\n    val out = File(tmp, "report.txt").readText()\n    assertTrue(out.contains("retry"))\n}\n',
    ),
    (
        "source-text-in-test",
        "Tests/AppTests/ShipTests.swift",
        'func testA() throws {\n    let src = try String(contentsOfFile: "Sources/App/Ship.swift")\n    XCTAssertTrue(src.contains("retry"))\n}\n',
        'func testA() throws {\n    let out = try String(contentsOfFile: "report.txt")\n    XCTAssertTrue(out.contains("retry"))\n}\n',
    ),
    (
        "source-text-in-test",
        "tests/App.Tests/ShipTests.cs",
        '[Fact]\npublic void A()\n{\n    var src = File.ReadAllText(Path.Combine(Root, "Ship.cs"));\n    Assert.Contains("retry", src);\n}\n',
        '[Fact]\npublic void A()\n{\n    var output = File.ReadAllText(Path.Combine(dir, "report.txt"));\n    Assert.Contains("retry", output);\n}\n',
    ),
    (
        "source-text-in-test",
        "ship_test.go",
        'func TestA(t *testing.T) {\n\tsrc, _ := os.ReadFile("ship.go")\n\tif !strings.Contains(string(src), "retry") {\n\t\tt.Fatal("no retry")\n\t}\n}\n',
        'func TestA(t *testing.T) {\n\tout, _ := os.ReadFile(filepath.Join(t.TempDir(), "report.txt"))\n\tif !strings.Contains(string(out), "retry") {\n\t\tt.Fatal("no retry")\n\t}\n}\n',
    ),
    ("system-start-in-test", "tests/t.sh", "docker run --rm app\n", '. ./lib.sh\n[ "$(name app)" = x ]\n'),
    (
        "program-for-function",
        "tests/test_a.py",
        "def test_a():\n    assert subprocess.run([sys.executable, TOOL, 'x']).returncode == 0\n",
        "def test_a():\n    assert tool.main(['x']) == 0\n",
    ),
    ("tautology", "tests/ATests.cs", "[Fact] public void A() { Assert.True(true); }\n", "[Fact] public void A() { Assert.True(F()); }\n"),
    ("tautology", "tests/test_a.py", "def test_a():\n    assert True\n", "def test_a():\n    assert f()\n"),
    ("tautology", "src/a.spec.js", "it('a', () => { expect(x).toBe(x) })\n", "it('a', () => { expect(x).toBe(2) })\n"),
    (
        "test-without-assert",
        "tests/ATests.cs",
        "class T {\n  [Fact]\n  public void A() { var x = F(); }\n}\n",
        "class T {\n  [Fact]\n  public void A() { Assert.Equal(1, F()); }\n}\n",
    ),
    ("test-without-assert", "tests/test_a.py", "def test_a():\n    f()\n", "def test_a():\n    assert f() == 1\n"),
    ("test-without-assert", "src/a.test.ts", "test('a', () => { f() })\n", "test('a', () => { expect(f()).toBe(1) })\n"),
    (
        "test-without-assert",
        "app/src/test/ATest.kt",
        "class T {\n  @Test\n  fun a() { val x = f() }\n}\n",
        "class T {\n  @Test\n  fun a() { assertEquals(1, f()) }\n}\n",
    ),
    ("sleep-in-test", "tests/ATests.cs", "[Fact] public void A() { Thread.Sleep(500); Assert.True(F()); }\n", "[Fact] public void A() { Assert.True(F()); }\n"),
    ("sleep-in-test", "tests/test_a.py", "def test_a():\n    time.sleep(1)\n    assert f()\n", "def test_a():\n    assert f()\n"),
    (
        "empty-catch",
        "src/A.cs",
        "class A { void M() { try { F(); } catch (Exception) { } } }\n",
        "class A { void M() { try { F(); } catch (IOException e) { log.Warn(e); throw; } } }\n",
    ),
    ("empty-catch", "src/a.py", "try:\n    f()\nexcept ValueError:\n    pass\n", "try:\n    f()\nexcept ValueError:\n    log.warning('x')\n"),
    ("empty-catch", "src/a.ts", "try { f() } catch (e) { }\n", "try { f() } catch (e) { log(e) }\n"),
    ("empty-catch", "src/A.kt", "fun a() {\n  try { f() } catch (e: Exception) { }\n}\n", "fun a() {\n  try { f() } catch (e: IOException) { log(e) }\n}\n"),
    ("bare-except", "src/a.py", "try:\n    f()\nexcept:\n    raise\n", "try:\n    f()\nexcept OSError:\n    raise\n"),
    ("rethrow-loses-stack", "src/A.cs", "catch (Exception ex) { Log(ex); throw ex; }\n", "catch (Exception ex) { Log(ex); throw; }\n"),
    ("async-void", "src/A.cs", "public async void Run() { await F(); }\n", "public async Task Run() { await F(); }\n"),
    ("suppress-warning", "src/A.cs", "#pragma warning disable CS8618\n", 'public string Name { get; init; } = "";\n'),
    ("suppress-warning", "src/a.py", "import os  # noqa\n", "import os\n"),
    ("suppress-warning", "src/a.ts", "// @ts-ignore\nconst x: number = y\n", "const x: number = Number(y)\n"),
    (
        "suppress-warning",
        "src/A.kt",
        '@Suppress("TooGenericExceptionCaught")\nfun a() = 1\n',
        '@Suppress("TooGenericExceptionCaught") // a provider can fail in any way\nfun a() = 1\n',
    ),
    (
        "weakened-gate",
        "Directory.Build.props",
        "<Project><PropertyGroup><TreatWarningsAsErrors>false</TreatWarningsAsErrors></PropertyGroup></Project>\n",
        "<Project><PropertyGroup><TreatWarningsAsErrors>true</TreatWarningsAsErrors></PropertyGroup></Project>\n",
    ),
    (
        "weakened-gate",
        ".github/workflows/ci.yml",
        "jobs:\n  t:\n    steps:\n      - run: dotnet test\n        continue-on-error: true\n",
        "jobs:\n  t:\n    steps:\n      - run: dotnet test\n",
    ),
    (
        "weakened-gate",
        "Directory.Build.props",
        "<Project><PropertyGroup><NuGetAudit>false</NuGetAudit></PropertyGroup></Project>\n",
        "<Project><PropertyGroup><NuGetAudit>true</NuGetAudit></PropertyGroup></Project>\n",
    ),
    ("stub", "src/A.cs", "public int F() => throw new NotImplementedException();\n", "public int F() => 1;\n"),
    ("stub", "src/a.py", "def f():\n    raise NotImplementedError\n", "def f():\n    return 1\n"),
    ("todo-comment", "src/A.cs", "// TODO: handle retries\nvar x = 1;\n", "// TODO(#42): handle retries\nvar x = 1;\n"),
    ("commented-out-code", "src/A.cs", "// var old = Compute(x);\nvar y = 1;\n", "// The old path computed this eagerly.\nvar y = 1;\n"),
    ("commented-out-code", "src/a.py", "# import json\nx = 1\n", "# json is imported lazily below\nx = 1\n"),
    ("debug-leftover", "src/a.ts", "debugger;\nf()\n", "f()\n"),
    ("debug-leftover", "src/a.py", "breakpoint()\nf()\n", "f()\n"),
    ("merge-conflict", "src/a.txt", "<<<<<<< HEAD\na\n=======\nb\n>>>>>>> x\n", "a\n"),
    ("merge-conflict", "docs/a.md", "text\n||||||| cd8baa8\nmore\n", "text\nmore\n"),
    ("private-key", "deploy/key.txt", "-----BEGIN OPENSSH PRIVATE KEY-----\nabc\n", "see vault://deploy/key\n"),
    ("trailing-whitespace", "src/a.py", "x = 1   \n", "x = 1\n"),
    ("final-newline", "src/a.py", "x = 1", "x = 1\n"),
    ("plaintext-env", ".env", "TOKEN=abc\n", None),
    ("typo", "src/a.py", "# teh value\nx = 1\n", "# the value\nx = 1\n"),
    ("ruff", "src/a.py", "def f():\n    return undefined_name\n", "def f(undefined_name):\n    return undefined_name\n"),
    (
        "ef-raw-sql-concat",
        "src/Repo.cs",
        'class R { void M() { db.Users.FromSqlRaw("SELECT * FROM Users WHERE Name = \'" + name + "\'"); } }\n',
        'class R { void M() { db.Users.FromSql($"SELECT * FROM Users WHERE Name = {name}"); } }\n',
    ),
    (
        "ef-raw-sql-concat",
        "src/Repo.cs",
        'class R { void M() { db.Database.ExecuteSqlRaw(string.Format("DELETE FROM T WHERE Id = {0}", id)); } }\n',
        'class R { void M() { db.Database.ExecuteSqlRaw("DELETE FROM T WHERE Id = {0}", id); } }\n',
    ),
    ("new-httpclient", "src/Client.cs", "class C { HttpClient h = new HttpClient(); }\n", "class C { C(IHttpClientFactory f) { h = f.CreateClient(); } }\n"),
    ("banned-time-api", "src/Clock.cs", "class C { DateTime T() => DateTime.UtcNow; }\n", "class C { DateTimeOffset T() => time.GetUtcNow(); }\n"),
    ("sync-over-async", "src/A.cs", "class A { int M() => Load().Result; }\n", "class A { async Task<int> M() => await Load(); }\n"),
    ("sync-over-async", "src/A.cs", "class A { void M() { Save().GetAwaiter().GetResult(); } }\n", "class A { async Task M() { await Save(); } }\n"),
    ("sync-over-async", "src/A.cs", "class A { int M() => Load().Wait(); }\n", "class A { async Task<int> M() => (await Load()).Result; }\n"),
    ("gc-collect", "src/A.cs", "class A { void M() { GC.Collect(); } }\n", "class A { void M() { } }\n"),
    (
        "log-interpolation",
        "src/A.cs",
        'class A { void M() { logger.LogInformation($"Saved {count} items"); } }\n',
        'class A { void M() { logger.LogInformation("Saved {Count} items", count); } }\n',
    ),
    (
        "compose-docker-socket-mount",
        "stacks/app/docker-compose.yml",
        "services:\n  a:\n    volumes:\n      - /var/run/docker.sock:/var/run/docker.sock:ro\n",
        "services:\n  a:\n    environment:\n      DOCKER_HOST: tcp://socket-proxy:2375\n",
    ),
    ("compose-privileged", "compose.yaml", "services:\n  a:\n    privileged: true\n", "services:\n  a:\n    cap_add:\n      - NET_ADMIN\n"),
    (
        "compose-port-on-all-interfaces",
        "docker-compose.yml",
        'services:\n  a:\n    ports:\n      - "8080:80"\n',
        'services:\n  a:\n    ports:\n      - "127.0.0.1:8080:80"\n',
    ),
    (
        "compose-port-on-all-interfaces",
        "docker-compose.yml",
        "services:\n  a:\n    ports:\n      - 5432:5432\n",
        'services:\n  a:\n    ports:\n      - "100.64.0.5:3000:3000"\n',
    ),
    (
        "allow-without-reason",
        "src/A.cs",
        "#pragma warning disable CS1 // agent-checks: allow suppress-warning\n",
        "#pragma warning disable CS1 // agent-checks: allow suppress-warning -- generated interop signature\n",
    ),
]


WARN = {
    "sleep-in-test",
    "live-network-in-test",
    "repo-scan-in-test",
    "system-start-in-test",
    "program-for-function",
    "typo",
    "final-newline",
    "trailing-whitespace",
    "new-httpclient",
    "banned-time-api",
    "sync-over-async",
    "gc-collect",
    "log-interpolation",
    "compose-port-on-all-interfaces",
}


@pytest.mark.parametrize("rule,path,bad,good", CASES, ids=[f"{c[0]}:{c[1]}" for c in CASES])
def test_rule(repo, rule, path, bad, good):
    key = "warnings" if rule in WARN else "findings"
    if rule == "source-text-in-test":  # it refuses only a read of a source file the repo has: tests/test_source_text.py
        for name in ("ship.py", "src/a.ts", "deploy.sh", "Sources/App/Ship.swift", "src/main/kotlin/Ship.kt", "Ship.cs", "ship.go"):
            repo.write(name, "x = 1\n")
        repo.commit("sources")
    repo.write(path, bad)
    repo.git("add", "-A")
    assert rule in repo.rules("--staged", key=key), f"{rule} should fire on:\n{bad}"
    if good is None:
        return
    repo.write(path, good)
    repo.git("add", "-A")
    assert rule not in repo.rules("--staged", key=key), f"{rule} should not fire on:\n{good}"


def test_only_added_lines_count(repo):
    repo.write("tests/ATests.cs", '[Fact(Skip = "old")]\npublic void A() { Assert.Equal(1, F()); }\n')
    repo.commit()
    repo.write("tests/ATests.cs", '[Fact(Skip = "old")]\npublic void A() { Assert.Equal(1, F()); }\n[Fact]\npublic void B() { Assert.Equal(2, G()); }\n')
    repo.git("add", "-A")
    code, out = repo.check("--staged")
    assert code == 0, out


def test_allow_marker_with_reason(repo):
    repo.write("src/A.cs", "// agent-checks: allow suppress-warning -- source generator needs instance methods\n#pragma warning disable CA1822\n")
    repo.git("add", "-A")
    code, out = repo.check("--staged")
    assert code == 0 and [f["rule"] for f in out["allowed"]] == ["suppress-warning"]


def test_marker_on_line_above(repo):
    repo.write("src/a.py", "# agent-checks: allow stub -- abstract hook that plugins override\ndef f():\n    raise NotImplementedError\n")
    repo.git("add", "-A")
    assert repo.check("--staged")[0] == 0


def test_unallowable_rule_ignores_marker(repo):
    repo.write("src/a.test.ts", "it.only('a', () => { expect(f()).toBe(1) }) // agent-checks: allow focused-test -- debugging one case\n")
    repo.git("add", "-A")
    assert "focused-test" in repo.rules("--staged")


def test_abstract_stub_is_fine(repo):
    repo.write("src/a.py", "class A(ABC):\n    @abstractmethod\n    def f(self):\n        raise NotImplementedError\n")
    repo.git("add", "-A")
    assert "stub" not in repo.rules("--staged")


def test_partial_staging_uses_index_content(repo):
    repo.write("src/A.cs", "class A {\n}\n")
    repo.commit()
    repo.write("src/A.cs", "class A {\n  void M() { try { F(); } catch (Exception) { } }\n}\n")
    repo.git("add", "-A")
    # Unstaged edit above the bad line shifts worktree line numbers; the check must read the index.
    repo.write("src/A.cs", "// header\n// more\nclass A {\n  void M() { try { F(); } catch (Exception) { } }\n}\n")
    _, out = repo.check("--staged")
    hits = [f for f in out["findings"] if f["rule"] == "empty-catch"]
    assert [f["line"] for f in hits] == [2]


def test_a_custom_fact_attribute_is_a_test_so_a_rename_is_no_deletion_and_a_removal_is(repo):
    def cs(*attrs):
        return "class T {\n" + "".join(f"  [{a}]\n  public void M{i}() {{ Assert.True(F{i}()); }}\n" for i, a in enumerate(attrs)) + "}\n"

    repo.write("tests/T.cs", cs("Fact", "BwrapFact", "DockerTheory"))
    repo.commit()
    repo.write("tests/T.cs", cs("CurlFact", "BwrapFact", "DockerTheory"))
    repo.git("add", "-A")
    assert "deleted-tests" not in repo.rules("--staged")
    repo.write("tests/T.cs", cs("Fact"))
    repo.git("add", "-A")
    assert "deleted-tests" in repo.rules("--staged")


def test_deleted_tests_and_env_allow(repo, monkeypatch):
    repo.write("tests/test_a.py", "def test_a():\n    assert f() == 1\n\ndef test_b():\n    assert g() == 2\n")
    repo.commit()
    repo.write("tests/test_a.py", "def test_a():\n    assert f() == 1\n")
    repo.git("add", "-A")
    assert {"deleted-tests", "deleted-assertions"} <= set(repo.rules("--staged"))
    monkeypatch.setenv("AGENT_CHECKS_ALLOW", "deleted-tests: g() was removed in this change; deleted-assertions: same reason as above")
    assert repo.check("--staged")[0] == 0


def test_out_of_scope(repo, monkeypatch):
    repo.write("src/a.py", "x = 1\n")
    repo.write("docs/b.md", "hello\n")
    repo.git("add", "-A")
    monkeypatch.setenv("AGENT_CHECKS_SCOPE", "src/**")
    _, out = repo.check("--staged")
    assert [(f["rule"], f["path"]) for f in out["findings"]] == [("out-of-scope", "docs/b.md")]


def test_base_mode_sees_committed_and_uncommitted(repo):
    repo.git("checkout", "-q", "-b", "feature")
    repo.write("src/A.cs", "public async void Run() { await F(); }\n")
    repo.commit()
    repo.write("src/B.cs", "public int F() => throw new NotImplementedException();\n")
    assert repo.rules("--base", "main") == ["async-void", "stub"]


def test_commit_mode(repo):
    repo.write("src/a.py", "breakpoint()\n")
    repo.commit()
    assert "debug-leftover" in repo.rules("--commit", "HEAD")


def test_config_disable_and_exclude(repo):
    repo.write(".agent-checks.toml", 'disable = ["todo-comment"]\nexclude = ["legacy/**"]\n')
    repo.commit()
    repo.write("src/a.py", "# TODO later\nx = 1\n")
    repo.write("legacy/b.py", "breakpoint()\n")
    repo.git("add", "-A")
    assert repo.check("--staged")[0] == 0


def test_unknown_rule_in_config_is_an_error(repo):
    repo.write(".agent-checks.toml", 'disable = ["no-such-rule"]\n')
    repo.git("add", "-A")
    from agent_checks import cli

    assert cli.main(["check", "-C", str(repo.root), "--staged"]) == 3


def test_warnings_do_not_fail(repo):
    repo.write("docs/a.md", "teh end")
    repo.git("add", "-A")
    code, out = repo.check("--staged")
    assert code == 0 and {f["rule"] for f in out["warnings"]} == {"typo", "final-newline"}


def test_severity_override(repo):
    repo.write(".agent-checks.toml", 'error = ["final-newline"]\n')
    repo.commit()
    repo.write("src/a.py", "x = 1")
    repo.git("add", "-A")
    assert repo.rules("--staged") == ["final-newline"]


def test_feature_removal_is_not_test_deletion(repo):
    repo.write("src/feature.py", "def f():\n    return 1\n")
    repo.write("tests/test_feature.py", "def test_f():\n    assert f() == 1\n")
    repo.commit()
    repo.git("rm", "-q", "src/feature.py", "tests/test_feature.py")
    assert repo.check("--staged")[0] == 0


def test_moved_test_is_not_deletion(repo):
    repo.write("tests/test_a.py", "def test_a():\n    assert f() == 1\n")
    repo.commit()
    repo.git("rm", "-q", "tests/test_a.py")
    repo.write("tests/test_b.py", "def test_a():\n    assert f() == 1\n")
    repo.git("add", "-A")
    assert repo.check("--staged")[0] == 0


def test_same_file_assert_helper(repo):
    repo.write("src/test/ATest.kt", "class T {\n  private fun shows(x: Int) { onNode(x).assertExists() }\n  @Test\n  fun a() = shows(1)\n}\n")
    repo.git("add", "-A")
    assert "test-without-assert" not in repo.rules("--staged")


def test_base_from_env(repo, monkeypatch):
    base = repo.git("rev-parse", "HEAD").strip()
    repo.write("src/A.cs", "public async void Run() { await F(); }\n")
    repo.commit()
    monkeypatch.setenv("AGENT_CHECKS_BASE", base)
    assert repo.rules() == ["async-void"]
    # An explicit mode wins over the environment.
    assert repo.rules("--commit", base) == []


def test_new_httpclient_is_fine_in_tests(repo):
    repo.write("tests/ClientTests.cs", "class C { HttpClient h = new HttpClient(); }\n")
    repo.git("add", "-A")
    assert "new-httpclient" not in repo.rules("--staged", key="warnings")


def test_compose_rules_ignore_other_yaml(repo):
    repo.write("k8s/app.yml", "spec:\n  privileged: true\n  ports:\n    - 8080:80\n")
    repo.git("add", "-A")
    assert not {"compose-privileged", "compose-port-on-all-interfaces"} & set(repo.rules("--staged", key="findings") + repo.rules("--staged", key="warnings"))


def test_tests_only_reports_the_smells_of_a_test_and_nothing_else(repo):
    repo.write("tests/test_a.py", "def test_a():\n    time.sleep(2)\n    assert True\n")
    repo.git("add", "-A")
    assert repo.rules("--staged", "--tests-only", key="warnings") == ["sleep-in-test"]
