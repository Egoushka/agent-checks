//! Checks one registry file against its kind and returns the problems, one per line.

use crate::kind::{Kind, Rows};
use std::collections::BTreeSet;
use toml::{Table, Value};

/// Present with content: a non-blank string, or any other value.
fn filled(row: &Table, k: &str) -> bool {
    match row.get(k) {
        None => false,
        Some(Value::String(s)) => !s.trim().is_empty(),
        Some(_) => true,
    }
}

/// The rows of a file as (id, row) in file order, plus the entries that could not be rows.
/// An array row without a usable id is named `row N` and reported unless `required` already reports it.
pub fn rows<'a>(kind: &Kind, file: &'a Table) -> (Vec<(String, &'a Table)>, Vec<String>) {
    let mut bad = Vec::new();
    let Some(v) = file.get(&kind.key) else {
        if !kind.optional {
            bad.push(format!("no [{}] rows", kind.key));
        }
        return (Vec::new(), bad);
    };
    let mut out = Vec::new();
    match (&kind.rows, v) {
        (Rows::Table, Value::Table(t)) => {
            for (id, r) in t {
                match r.as_table() {
                    Some(r) => out.push((id.clone(), r)),
                    None => bad.push(format!("{id}: not a table")),
                }
            }
        }
        (Rows::Array, Value::Array(a)) => {
            for (i, r) in a.iter().enumerate() {
                let Some(r) = r.as_table() else {
                    bad.push(format!("{}[{i}]: not a table", kind.key));
                    continue;
                };
                match r.get(&kind.id) {
                    Some(Value::String(s)) if !s.trim().is_empty() => out.push((s.clone(), r)),
                    other => {
                        let reported = other.is_none_or(|v| v.as_str().is_some())
                            && kind.required.contains(&kind.id);
                        if !reported {
                            bad.push(format!("row {i}: {} must be a non-blank string", kind.id));
                        }
                        out.push((format!("row {i}"), r));
                    }
                }
            }
        }
        _ => bad.push(format!(
            "`{}` has the wrong shape for rows = {:?}",
            kind.key, kind.rows
        )),
    }
    (out, bad)
}

fn check_row(kind: &Kind, id: &str, row: &Table, out: &mut Vec<String>) {
    if let Some(fields) = &kind.fields {
        for k in row.keys().filter(|k| !fields.contains(k)) {
            out.push(format!("{id}: unknown field `{k}`"));
        }
    }
    for k in kind.required.iter().filter(|k| !filled(row, k)) {
        out.push(format!("{id}: missing {k}"));
    }
    for (f, allowed) in &kind.enums {
        let Some(v) = row.get(f) else { continue };
        if !v.as_str().is_some_and(|v| allowed.iter().any(|a| a == v)) {
            out.push(format!("{id}: {f} must be one of {}", allowed.join(", ")));
        }
    }
    for w in &kind.when {
        if row.get(&w.field).and_then(Value::as_str) != Some(w.equals.as_str()) {
            continue;
        }
        let broken = w.require.iter().any(|k| !filled(row, k))
            || w.present.iter().any(|k| !row.contains_key(k))
            || w.forbid.iter().any(|k| row.contains_key(k));
        if broken {
            out.push(format!("{id}: {}", w.message));
        }
    }
}

pub fn check(kind: &Kind, file: &Table) -> Vec<String> {
    let (rows, mut out) = rows(kind, file);
    let mut seen = BTreeSet::new();
    for (id, row) in &rows {
        if kind.unique && !seen.insert(id.clone()) {
            out.push(format!("{id}: duplicate id"));
        }
        check_row(kind, id, row, &mut out);
    }
    for s in &kind.sections {
        let sec = file.get(&s.key).and_then(Value::as_table);
        if sec.is_none_or(|t| s.require.iter().any(|k| !filled(t, k))) {
            out.push(format!("[{}]: {}", s.key, s.message));
        }
    }
    out
}
