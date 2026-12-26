# Changelog


## v1.1.3 (2026-12-26)

### Fixes
- **version:** State the version once, in pyproject.toml



## v1.1.2 (2026-12-26)

### Fixes
- **tools:** Stop a hung tool and report it as not run



## v1.1.1 (2026-12-26)

### Fixes
- **test-smells:** See indented shell and Go-copy source tests, fall back to the config on origin/main



## v1.1.0 (2026-12-26)

### Features
- **reg:** A rule may name the last day it holds
- Rules for what a new test must not do, with advice from the edit hook

### Fixes
- **rules:** Count a custom Fact or Theory attribute as a test
- Source-text-in-test keeps refusing a real read and warns where it cannot show one

### Other
- **cli:** Say what to do when the public surface changes
- **reg:** Move to toml 1.2 with its serde feature (#43)



## v1.0.0 (2026-12-16)

### Features
- Count subcommand publishes an aggregate of open findings (#22)
- **doctor:** Redacted diagnostics report and a clean-install outsider check (#39)
- **reg:** Registry checker with kinds as data (#41)

### Fixes
- **diffcover:** Show enough decimals that a failing percent never reads as the threshold (#20)
- **action:** Install into a venv, not pipx (absent on the nickel pool) (#27)

### Other
- Owner PRs run no runner jobs (fast-tier status gates); full suite for fork/bot PRs and on main (#25)
- Repo contract files (ws repos apply) (#26)
- Dependabot patch and minor bumps merge themselves on green (#28)
- Cancel a superseded PR run (concurrency group per workflow and ref) (#29)
- Call the shared reusables (Egoushka/ci@v1) (#30)
- Cover agent-checks --version (#32)
- Add the guide the site renders (docs/guide) (#33)
- Repo contract files (ws repos apply) (#35)
- README in the shared README system (banner, demo, proven quickstart) (#36)
- Link the guide in the repo, the site page is not live (#37)
- Repo contract files (ws repos apply) (#38)
- How this repo lands through the landing service
- **cli:** Hold the subcommand list as the public surface (1.0 rule)


