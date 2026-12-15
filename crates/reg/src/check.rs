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

/// The rows of a file as (id, row) in file order.
pub fn rows<'a>(kind: &Kind, file: &'a Table) -> Result<Vec<(String, &'a Table)>, String> {
    let Some(v) = file.get(&kind.key) else {
        return Ok(Vec::new());
    };
    match (&kind.rows, v) {
        (Rows::Table, Value::Table(t)) => t
            .iter()
            .map(|(id, r)| {
                r.as_table()
                    .map(|r| (id.clone(), r))
                    .ok_or(format!("{id}: not a table"))
            })
            .collect(),
        (Rows::Array, Value::Array(a)) => Ok(a
            .iter()
            .enumerate()
            .filter_map(|(i, r)| r.as_table().map(|r| (i, r)))
            .map(|(i, r)| {
                let id = r.get(&kind.id).and_then(Value::as_str).unwrap_or("");
                (
                    if id.is_empty() {
                        format!("row {i}")
                    } else {
                        id.to_owned()
                    },
                    r,
                )
            })
            .collect()),
        _ => Err(format!(
            "`{}` has the wrong shape for rows = {:?}",
            kind.key, kind.rows
        )),
    }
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
        if let Some(v) = row.get(f).and_then(Value::as_str) {
            if !allowed.iter().any(|a| a == v) {
                out.push(format!("{id}: {f} must be one of {}", allowed.join(", ")));
            }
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
    let mut out = Vec::new();
    let rows = match rows(kind, file) {
        Ok(r) => r,
        Err(e) => return vec![e],
    };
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
