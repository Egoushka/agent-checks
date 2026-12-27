# Timing and calibration

Measured on an M-series MacBook with the machine under load (load average 25), `agent-checks check
--commit` as a fresh process over each repo's last 20 commits, interpreter start included
(`agent-checks bench` reproduces the in-process part):

| Repo | Median added lines | p50 | p95 |
|---|---|---|---|
| [chargehand](https://github.com/Egoushka/chargehand) (C#, TS) | 77 | 193 ms | 349 ms |
| A C# service | 494 | 218 ms | 482 ms |
| An Android app (Kotlin) | 58 | 179 ms | 369 ms |
| A TypeScript site | 27 | 163 ms | 233 ms |
| An infrastructure repo (YAML, shell, Python) | 5 | 165 ms | 233 ms |

The Claude Code hook on a 405-line C# file with 10 added lines: 169 ms p50, 389 ms p95.

Calibration: over the last 40 commits of 11 of my own repos (about 360 commits, written by me and by agents),
the error rules fired 22 times: 13 fixed delays in tests, 6 suppressions without a reason, 1
`continue-on-error`, and one commit that deleted 7 tests. Before the calibration pass the same history gave
220 findings; the drop came from moving typos and whitespace to warnings, reading assertion helpers
(`shows(...)`, `EnsureParsed(...)`) as assertions, and counting moved tests as moves.

The nine rules ported from my earlier standards repo were replayed over the last 40 commits of four of those repos: 7 hits, all genuine uses of the flagged API (6 `DateTimeOffset.UtcNow`,
1 `new HttpClient` with a custom handler); an audit of every tracked line found one false hit (an `await`ed
`.Result`) and one comment naming `docker.sock`, both fixed. All but the two error-level Compose rules and
the raw-SQL rule start as `warn`.
