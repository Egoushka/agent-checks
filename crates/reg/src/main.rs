//! reg: check TOML registries against kind definitions that are data.
//!
//!   reg check --kinds DIR KIND=FILE...     one line per problem, exit 1 when there is any
//!   reg get   --kinds DIR KIND=FILE ID     one row as JSON

mod check;
mod kind;

use kind::Kind;
use std::process::ExitCode;
use toml::Table;

fn usage() -> ExitCode {
    eprintln!("usage: reg check --kinds DIR KIND=FILE... | reg get --kinds DIR KIND=FILE ID");
    ExitCode::from(2)
}

fn load(dir: &str, pair: &str) -> Result<(Kind, Table, String), String> {
    let (name, file) = pair
        .split_once('=')
        .ok_or(format!("{pair}: expected KIND=FILE"))?;
    let kpath = format!("{dir}/{name}.toml");
    let ksrc = std::fs::read_to_string(&kpath).map_err(|e| format!("{kpath}: {e}"))?;
    let kind = Kind::parse(&ksrc, &kpath)?;
    if kind.name != name {
        return Err(format!(
            "{kpath}: declares kind `{}`, loaded as `{name}`",
            kind.name
        ));
    }
    let src = std::fs::read_to_string(file).map_err(|e| format!("{file}: {e}"))?;
    let table: Table = src.parse().map_err(|e| format!("{file}: {e}"))?;
    Ok((kind, table, file.to_owned()))
}

fn run(args: &[String]) -> Result<ExitCode, String> {
    let (verb, rest) = args.split_first().ok_or("no verb")?;
    let (flag, rest) = rest.split_first().ok_or("no --kinds")?;
    let (dir, rest) = rest.split_first().ok_or("no kinds dir")?;
    if flag != "--kinds" || rest.is_empty() {
        return Ok(usage());
    }
    match verb.as_str() {
        "check" => {
            // A file that cannot load must not hide the problems of the others: check them all, then exit 2.
            let (mut bad, mut broken) = (0, 0);
            for pair in rest {
                let (kind, table, file) = match load(dir, pair) {
                    Ok(l) => l,
                    Err(e) => {
                        eprintln!("reg: {e}");
                        broken += 1;
                        continue;
                    }
                };
                for p in check::check(&kind, &table) {
                    println!("{file}: {p}");
                    bad += 1;
                }
            }
            Ok(match (broken, bad) {
                (0, 0) => ExitCode::SUCCESS,
                (0, _) => ExitCode::FAILURE,
                _ => ExitCode::from(2),
            })
        }
        "get" if rest.len() == 2 => {
            let (kind, table, file) = load(dir, &rest[0])?;
            let (rows, _) = check::rows(&kind, &table);
            let (_, row) = rows
                .into_iter()
                .find(|(id, _)| *id == rest[1])
                .ok_or(format!("{file}: no row {}", rest[1]))?;
            println!("{}", serde_json::to_string(row).map_err(|e| e.to_string())?);
            Ok(ExitCode::SUCCESS)
        }
        _ => Ok(usage()),
    }
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    run(&args).unwrap_or_else(|e| {
        eprintln!("reg: {e}");
        ExitCode::from(2)
    })
}
