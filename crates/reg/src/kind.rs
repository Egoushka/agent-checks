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
    pub optional: bool,
    pub fields: Option<Vec<String>>,
    pub required: Vec<String>,
    pub enums: BTreeMap<String, Vec<String>>,
    pub when: Vec<When>,
    pub sections: Vec<Section>,
}

const KIND_KEYS: &[&str] = &[
    "kind", "rows", "key", "id", "unique", "optional", "fields", "required", "enum", "when",
    "section",
];
const WHEN_KEYS: &[&str] = &["field", "equals", "require", "present", "forbid", "message"];
const SECTION_KEYS: &[&str] = &["key", "require", "message"];

fn known(t: &Table, keys: &[&str], at: &str) -> Result<(), String> {
    match t.keys().find(|k| !keys.contains(&k.as_str())) {
        Some(k) => Err(format!("{at}: unknown key `{k}`")),
        None => Ok(()),
    }
}

fn flag(t: &Table, k: &str, at: &str) -> Result<bool, String> {
    match t.get(k) {
        None => Ok(false),
        Some(Value::Boolean(b)) => Ok(*b),
        Some(_) => Err(format!("{at}: `{k}` must be true or false")),
    }
}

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
        known(&t, KIND_KEYS, at)?;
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
                known(w, WHEN_KEYS, &format!("{at}: [[when]]"))?;
                if !["require", "present", "forbid"]
                    .iter()
                    .any(|k| w.contains_key(*k))
                {
                    return Err(format!("{at}: [[when]] needs require, present or forbid"));
                }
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
                known(s, SECTION_KEYS, &format!("{at}: [[section]]"))?;
                Ok(Section {
                    key: string(s, "key", at)?,
                    require: strings(s, "require", at)?,
                    message: string(s, "message", at)?,
                })
            })
            .collect::<Result<_, String>>()?;
        let kind = Kind {
            name: string(&t, "kind", at)?,
            key: string(&t, "key", at)?,
            id: match t.get("id") {
                None => "id".to_owned(),
                Some(_) => string(&t, "id", at)?,
            },
            unique: flag(&t, "unique", at)?,
            optional: flag(&t, "optional", at)?,
            fields: t
                .get("fields")
                .map(|_| strings(&t, "fields", at))
                .transpose()?,
            required: strings(&t, "required", at)?,
            rows,
            enums,
            when,
            sections,
        };
        kind.named_fields_exist(at)?;
        Ok(kind)
    }

    /// With a closed field list, every field the kind names must be on it: a typo would check nothing.
    fn named_fields_exist(&self, at: &str) -> Result<(), String> {
        let Some(fields) = &self.fields else {
            return Ok(());
        };
        let id = (self.rows == Rows::Array).then_some(&self.id);
        let named = id
            .into_iter()
            .chain(&self.required)
            .chain(self.enums.keys())
            .chain(self.when.iter().flat_map(|w| {
                std::iter::once(&w.field)
                    .chain(&w.require)
                    .chain(&w.present)
                    .chain(&w.forbid)
            }));
        for f in named {
            if !fields.contains(f) {
                return Err(format!("{at}: `{f}` is not in fields"));
            }
        }
        Ok(())
    }
}
