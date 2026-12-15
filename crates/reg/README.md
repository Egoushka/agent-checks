# reg

`reg` checks TOML registries against kind definitions, and the kind definitions are TOML files too. To add a kind of
registry (rules, constants, resources, feature flags), write one file in `kinds/`. You don't change any code.

```sh
reg check --kinds kinds constant=examples/constants.toml resource=examples/resources.toml rule=examples/rules.toml
reg get --kinds kinds resource=examples/resources.toml cpu     # one row as JSON
```

`check` prints one line per problem, `<file>: <row id>: <message>`, and exits 1 when it finds any (2 on a bad
argument or an unreadable file).

## Kind file

| Key | Meaning |
|---|---|
| `kind` | the name; must match the file name and the `KIND=` on the command line |
| `rows` | `table`: rows are `[<key>.<id>]` and the table key is the id; `array`: rows are `[[<key>]]` with an id field |
| `key` | the top-level key that holds the rows |
| `id` | for `array`: the field holding the id (default `id`) |
| `unique` | `true` fails a repeated id |
| `optional` | `true` lets a file have no rows of this kind; otherwise a missing key is a problem |
| `fields` | the closed list of allowed fields; leave it out to allow any |
| `required` | fields that must be present and, for strings, not blank |
| `[enum]` | `field = ["A", "B"]`: allowed values of a string field |
| `[[when]]` | `field`, `equals`, then `require` (present and not blank), `present` (present, any value), `forbid` (absent), `message` |
| `[[section]]` | a file-level table that must exist: `key`, `require`, `message` |

`kinds/rule.toml` describes an agent instruction as a row. A rule says what enforces it (`enforced_by`) or, when
nothing does, which check is missing (`missing`), so a rule with no enforcement and no named gap fails the check.

## Build

`cargo build --release` in this folder; `cargo test` runs the CLI tests in `tests/`.
