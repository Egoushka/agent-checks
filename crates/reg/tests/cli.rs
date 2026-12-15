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
