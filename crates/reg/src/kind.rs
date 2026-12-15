//! A kind definition: the shape and the rules one registry's rows must follow, read from a TOML file.

use std::collections::BTreeMap;
use toml::{Table, Value};

#[derive(Debug, Clone, PartialEq)]
pub enum Rows {
    /// `[<key>.<id>]`: the id is the table key.
    Table,
    /// `[[<key>]]`: the id is the row's `id` field.
    Array,
}

#[derive(Debug, Clone)]
pub struct When {
    pub field: String,
    pub equals: String,
    pub require: Vec<String>,
    pub present: Vec<String>,
    pub forbid: Vec<String>,
    pub message: String,
}

#[derive(Debug, Clone)]
pub struct Section {
    pub key: String,
    pub require: Vec<String>,
    pub message: String,
}

#[derive(Debug, Clone)]
pub struct Kind {
    pub name: String,
    pub rows: Rows,
    pub key: String,
    pub id: String,
    pub unique: bool,
    pub fields: Option<Vec<String>>,
    pub required: Vec<String>,
    pub enums: BTreeMap<String, Vec<String>>,
    pub when: Vec<When>,
    pub sections: Vec<Section>,
}

const KIND_KEYS: &[&str] = &[
    "kind", "rows", "key", "id", "unique", "fields", "required", "enum", "when", "section",
];

fn strings(t: &Table, k: &str, at: &str) -> Result<Vec<String>, String> {
    match t.get(k) {
        None => Ok(Vec::new()),
        Some(Value::Array(a)) => a
            .iter()
            .map(|v| {
                v.as_str()
                    .map(str::to_owned)
                    .ok_or(format!("{at}: `{k}` holds a non-string"))
            })
            .collect(),
        Some(_) => Err(format!("{at}: `{k}` must be an array of strings")),
    }
}

fn string(t: &Table, k: &str, at: &str) -> Result<String, String> {
    t.get(k)
        .and_then(Value::as_str)
        .map(str::to_owned)
        .ok_or(format!("{at}: `{k}` must be a string"))
}

fn tables<'a>(t: &'a Table, k: &str, at: &str) -> Result<Vec<&'a Table>, String> {
    match t.get(k) {
        None => Ok(Vec::new()),
        Some(Value::Array(a)) => a
            .iter()
            .map(|v| {
                v.as_table()
                    .ok_or(format!("{at}: [[{k}]] holds a non-table"))
            })
            .collect(),
        Some(_) => Err(format!("{at}: `{k}` must be [[{k}]] tables")),
    }
}

impl Kind {
    pub fn parse(src: &str, at: &str) -> Result<Kind, String> {
        let t: Table = src.parse().map_err(|e| format!("{at}: {e}"))?;
        for k in t.keys() {
            if !KIND_KEYS.contains(&k.as_str()) {
                return Err(format!("{at}: unknown kind key `{k}`"));
            }
        }
        let rows = match string(&t, "rows", at)?.as_str() {
            "table" => Rows::Table,
            "array" => Rows::Array,
            other => return Err(format!("{at}: rows must be table or array, not {other}")),
        };
        let mut enums = BTreeMap::new();
        if let Some(e) = t.get("enum") {
            let e = e
                .as_table()
                .ok_or(format!("{at}: [enum] must be a table"))?;
            for f in e.keys() {
                enums.insert(f.clone(), strings(e, f, at)?);
            }
        }
        let when = tables(&t, "when", at)?
            .into_iter()
            .map(|w| {
                Ok(When {
                    field: string(w, "field", at)?,
                    equals: string(w, "equals", at)?,
                    require: strings(w, "require", at)?,
                    present: strings(w, "present", at)?,
                    forbid: strings(w, "forbid", at)?,
                    message: string(w, "message", at)?,
                })
            })
            .collect::<Result<_, String>>()?;
        let sections = tables(&t, "section", at)?
            .into_iter()
            .map(|s| {
                Ok(Section {
                    key: string(s, "key", at)?,
                    require: strings(s, "require", at)?,
                    message: string(s, "message", at)?,
                })
            })
            .collect::<Result<_, String>>()?;
        Ok(Kind {
            name: string(&t, "kind", at)?,
            key: string(&t, "key", at)?,
            id: t
                .get("id")
                .and_then(Value::as_str)
                .unwrap_or("id")
                .to_owned(),
            unique: t.get("unique").and_then(Value::as_bool).unwrap_or(false),
            fields: t
                .get("fields")
                .map(|_| strings(&t, "fields", at))
                .transpose()?,
            required: strings(&t, "required", at)?,
            rows,
            enums,
            when,
            sections,
        })
    }
}
