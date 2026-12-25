use std::process::Command;

fn reg(args: &[&str]) -> (i32, String) {
    let o = Command::new(env!("CARGO_BIN_EXE_reg"))
        .args(args)
        .current_dir(env!("CARGO_MANIFEST_DIR"))
        .output()
        .unwrap();
    (
        o.status.code().unwrap(),
        String::from_utf8_lossy(&o.stdout).into_owned(),
    )
}

fn planted(name: &str, body: &str) -> String {
    let dir = std::path::Path::new(env!("CARGO_TARGET_TMPDIR"));
    let p = dir.join(name);
    std::fs::write(&p, body).unwrap();
    p.to_string_lossy().into_owned()
}

const GOOD: &[&str] = &[
    "constant=examples/constants.toml",
    "resource=examples/resources.toml",
    "rule=examples/rules.toml",
];

#[test]
fn examples_pass() {
    let mut a = vec!["check", "--kinds", "kinds"];
    a.extend(GOOD);
    assert_eq!(reg(&a), (0, String::new()));
}

#[test]
fn constant_rules() {
    let f = planted(
        "c.toml",
        "[entry.owner_no_quote]\nclass = \"OWNER\"\nvalue = 2\nsource = \"s\"\nowner = \"o\"\nwhy = \"w\"\nwrong_when = \"x\"\n\
         [entry.derive_with_value]\nclass = \"DERIVE\"\nvalue = 3\nderive = \"d\"\ncold = \"c\"\nsource = \"s\"\nowner = \"o\"\nwhy = \"w\"\nwrong_when = \"x\"\n\
         [entry.bad_class]\nclass = \"GUESS\"\nsource = \" \"\nowner = \"o\"\nwhy = \"w\"\nwrong_when = \"x\"\n",
    );
    let (code, out) = reg(&["check", "--kinds", "kinds", &format!("constant={f}")]);
    assert_eq!(code, 1);
    for want in [
        "owner_no_quote: OWNER needs",
        "derive_with_value: DERIVE carries no value",
        "bad_class: class must be one of",
        "bad_class: missing source",
        "[cold_start]: the cold-start rule",
    ] {
        assert!(out.contains(want), "no `{want}` in:\n{out}");
    }
}

#[test]
fn resource_rules() {
    let row = "class = \"c\"\nunit = \"u\"\nread = \"r\"\nlever = \"l\"\nmover = \"m\"\nhistory = \"h\"\n";
    let f = planted(
        "r.toml",
        &format!(
            "[[resource]]\nid = \"no_missing\"\nreader = \"unknown\"\n{row}\
             [[resource]]\nid = \"twice\"\nreader = \"x\"\nlimit = 4\n{row}\
             [[resource]]\nid = \"twice\"\nreader = \"x\"\n{row}\
             [[resource]]\nreader = \"x\"\n{row}"
        ),
    );
    let (code, out) = reg(&["check", "--kinds", "kinds", &format!("resource={f}")]);
    assert_eq!(code, 1);
    for want in [
        "no_missing: reader is unknown",
        "twice: unknown field `limit`",
        "twice: duplicate id",
        "row 3: missing id",
    ] {
        assert!(out.contains(want), "no `{want}` in:\n{out}");
    }
}

#[test]
fn a_rule_may_name_its_last_day() {
    let f = planted(
        "until.toml",
        "[[rule]]\nid = \"dated\"\ntext = \"t\"\nwhy = \"w\"\nsource = \"agent\"\nenforced_by = \"x\"\nuntil = 2026-12-28\n",
    );
    let (code, out) = reg(&["check", "--kinds", "kinds", &format!("rule={f}")]);
    assert_eq!(code, 0, "{out}");
}

#[test]
fn rule_rules() {
    let f = planted(
        "u.toml",
        "[[rule]]\nid = \"unenforced\"\ntext = \"t\"\nwhy = \"w\"\nsource = \"owner\"\nenforced_by = \"none\"\n",
    );
    let (_, out) = reg(&["check", "--kinds", "kinds", &format!("rule={f}")]);
    assert!(out.contains("unenforced: an owner rule holds"), "{out}");
    assert!(
        out.contains("unenforced: nothing enforces this rule"),
        "{out}"
    );
}

#[test]
fn get_prints_one_row() {
    let (code, out) = reg(&[
        "get",
        "--kinds",
        "kinds",
        "resource=examples/resources.toml",
        "cpu",
    ]);
    assert_eq!(code, 0);
    assert!(out.contains("\"reader\":\"loadavg\""), "{out}");
}

#[test]
fn kind_name_must_match() {
    let dir = std::path::Path::new(env!("CARGO_TARGET_TMPDIR")).join("kinds");
    std::fs::create_dir_all(&dir).unwrap();
    std::fs::write(
        dir.join("x.toml"),
        "kind = \"y\"\nrows = \"array\"\nkey = \"x\"\n",
    )
    .unwrap();
    let f = planted("x.toml", "");
    let (code, _) = reg(&["check", "--kinds", dir.to_str().unwrap(), &format!("x={f}")]);
    assert_eq!(code, 2);
}

fn kind_dir(name: &str, body: &str) -> String {
    let dir = std::path::Path::new(env!("CARGO_TARGET_TMPDIR")).join(format!("kinds-{name}"));
    std::fs::create_dir_all(&dir).unwrap();
    std::fs::write(dir.join(format!("{name}.toml")), body).unwrap();
    dir.to_string_lossy().into_owned()
}

#[test]
fn rows_that_are_not_rows_are_problems() {
    let typo = planted("typo.toml", "[[resources]]\nid = \"a\"\n");
    let junk = planted("junk.toml", "resource = [1, \"x\"]\n");
    let (code, out) = reg(&[
        "check",
        "--kinds",
        "kinds",
        &format!("resource={typo}"),
        &format!("resource={junk}"),
    ]);
    assert_eq!(code, 1);
    for want in [
        "no [resource] rows",
        "resource[0]: not a table",
        "resource[1]: not a table",
    ] {
        assert!(out.contains(want), "{want} not in {out}");
    }
}

#[test]
fn array_id_is_checked_without_required() {
    let dir = kind_dir(
        "loose",
        "kind = \"loose\"\nrows = \"array\"\nkey = \"item\"\nunique = true\n",
    );
    let f = planted("loose.toml", "[[item]]\nname = \"a\"\n[[item]]\nid = 5\n");
    let (code, out) = reg(&["check", "--kinds", &dir, &format!("loose={f}")]);
    assert_eq!(code, 1);
    assert!(
        out.contains("row 0: id must be a non-blank string"),
        "{out}"
    );
    assert!(
        out.contains("row 1: id must be a non-blank string"),
        "{out}"
    );
}

#[test]
fn enum_rejects_a_non_string() {
    let f = planted(
        "enum.toml",
        "[[rule]]\nid = \"r\"\ntext = \"t\"\nwhy = \"w\"\nsource = 5\nenforced_by = \"x\"\n",
    );
    let (code, out) = reg(&["check", "--kinds", "kinds", &format!("rule={f}")]);
    assert_eq!(code, 1);
    assert!(out.contains("r: source must be one of"), "{out}");
}

#[test]
fn malformed_kinds_are_refused() {
    let base = "rows = \"array\"\nkey = \"item\"\n";
    for (name, extra, want) in [
        (
            "k1",
            "[[when]]\nfield = \"a\"\nequals = \"b\"\nrequires = [\"c\"]\nmessage = \"m\"\n",
            "unknown key `requires`",
        ),
        (
            "k2",
            "[[when]]\nfield = \"a\"\nequals = \"b\"\nmessage = \"m\"\n",
            "needs require, present or forbid",
        ),
        (
            "k3",
            "[[section]]\nkey = \"s\"\nrequired = [\"r\"]\nmessage = \"m\"\n",
            "unknown key `required`",
        ),
        ("k4", "unique = \"yes\"\n", "`unique` must be true or false"),
        ("k5", "id = 5\n", "`id` must be a string"),
        (
            "k6",
            "fields = [\"id\", \"a\"]\nrequired = [\"b\"]\n",
            "`b` is not in fields",
        ),
        (
            "k7",
            "fields = [\"id\"]\n[enum]\nclass = [\"A\"]\n",
            "`class` is not in fields",
        ),
    ] {
        let dir = kind_dir(name, &format!("kind = \"{name}\"\n{base}{extra}"));
        let f = planted(&format!("{name}.toml"), "[[item]]\nid = \"a\"\n");
        let o = Command::new(env!("CARGO_BIN_EXE_reg"))
            .args(["check", "--kinds", &dir, &format!("{name}={f}")])
            .output()
            .unwrap();
        assert_eq!(o.status.code(), Some(2), "{name}");
        let err = String::from_utf8_lossy(&o.stderr);
        assert!(err.contains(want), "{name}: {want} not in {err}");
    }
}

#[test]
fn a_broken_file_does_not_hide_the_others() {
    let bad = planted("dup.toml", "[[resource]]\nid = \"x\"\n");
    let (code, out) = reg(&[
        "check",
        "--kinds",
        "kinds",
        &format!("resource={bad}"),
        "resource=no/such/file.toml",
    ]);
    assert_eq!(code, 2);
    assert!(out.contains("x: missing class"), "{out}");
}
