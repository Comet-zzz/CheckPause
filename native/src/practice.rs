use std::collections::{HashMap, HashSet};
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::Path;

use chrono::{DateTime, Duration, FixedOffset, NaiveDate, NaiveDateTime, TimeZone, Utc};
use pyo3::exceptions::{PyRuntimeError, PyValueError};
use pyo3::prelude::*;
use serde_json::{json, Value};

use crate::JSONL_NEWLINE;

// --- Python value semantics -------------------------------------------------

fn py_str(value: &Value) -> String {
    match value {
        Value::Null => "None".to_owned(),
        Value::Bool(true) => "True".to_owned(),
        Value::Bool(false) => "False".to_owned(),
        Value::Number(number) => number.to_string(),
        Value::String(text) => text.clone(),
        other => other.to_string(),
    }
}

fn py_truthy(value: &Value) -> bool {
    match value {
        Value::Null => false,
        Value::Bool(value) => *value,
        Value::Number(number) => number.as_f64().map(|value| value != 0.0).unwrap_or(true),
        Value::String(text) => !text.is_empty(),
        Value::Array(items) => !items.is_empty(),
        Value::Object(map) => !map.is_empty(),
    }
}

fn str_or_empty(value: Option<&Value>) -> String {
    match value {
        Some(value) if py_truthy(value) => py_str(value).trim().to_owned(),
        _ => String::new(),
    }
}

/// Python's ``int(str(value).strip())``: accepts integer strings (including
/// underscores between digits) but rejects floats, bools and null.
fn py_int_from_str(text: &str) -> Option<i64> {
    let text = text.trim();
    let mut chars = text.chars().peekable();
    let negative = match chars.peek() {
        Some('-') => {
            chars.next();
            true
        }
        Some('+') => {
            chars.next();
            false
        }
        _ => false,
    };
    let mut digits = String::new();
    let mut previous_was_digit = false;
    while let Some(character) = chars.next() {
        if character == '_' {
            if !previous_was_digit || !chars.peek().is_some_and(|next| next.is_ascii_digit()) {
                return None;
            }
            previous_was_digit = false;
            continue;
        }
        if !character.is_ascii_digit() {
            return None;
        }
        digits.push(character);
        previous_was_digit = true;
    }
    if digits.is_empty() {
        return None;
    }
    let value: i128 = digits.parse().ok()?;
    let value = if negative { -value } else { value };
    i64::try_from(value).ok()
}

/// Python's ``int(value)``: numbers are truncated toward zero, integer strings
/// are parsed, and bools become 0/1.
pub(crate) fn py_int(value: &Value) -> Option<i64> {
    match value {
        Value::Number(number) => {
            if let Some(value) = number.as_i64() {
                return Some(value);
            }
            let value = number.as_f64()?;
            if !value.is_finite() {
                return None;
            }
            let truncated = value.trunc();
            if truncated < i64::MIN as f64 || truncated > i64::MAX as f64 {
                return None;
            }
            Some(truncated as i64)
        }
        Value::String(text) => py_int_from_str(text),
        Value::Bool(value) => Some(if *value { 1 } else { 0 }),
        _ => None,
    }
}

fn to_int(value: Option<&Value>) -> Option<i64> {
    match value? {
        Value::Number(number) => number.as_i64(),
        Value::String(text) => py_int_from_str(text),
        _ => None,
    }
}

// --- timestamps -------------------------------------------------------------

fn parse_timestamp_str(text: &str) -> Option<DateTime<FixedOffset>> {
    let text = text.trim();
    if text.is_empty() {
        return None;
    }
    if let Ok(value) = DateTime::parse_from_rfc3339(text) {
        return Some(value);
    }
    for format in [
        "%Y-%m-%dT%H:%M:%S%.f%z",
        "%Y-%m-%d %H:%M:%S%.f%z",
        "%Y-%m-%dT%H:%M%z",
        "%Y-%m-%d %H:%M%z",
    ] {
        if let Ok(value) = DateTime::parse_from_str(text, format) {
            return Some(value);
        }
    }
    for format in [
        "%Y-%m-%dT%H:%M:%S%.f",
        "%Y-%m-%d %H:%M:%S%.f",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d %H:%M",
    ] {
        if let Ok(naive) = NaiveDateTime::parse_from_str(text, format) {
            return Some(Utc.from_utc_datetime(&naive).fixed_offset());
        }
    }
    if let Ok(date) = NaiveDate::parse_from_str(text, "%Y-%m-%d") {
        return date
            .and_hms_opt(0, 0, 0)
            .map(|naive| Utc.from_utc_datetime(&naive).fixed_offset());
    }
    None
}

fn parse_timestamp(value: Option<&Value>) -> Option<DateTime<FixedOffset>> {
    let value = value?;
    match value.as_str() {
        Some(text) => parse_timestamp_str(text),
        None => parse_timestamp_str(&py_str(value)),
    }
}

// --- files ------------------------------------------------------------------

fn ensure_parent(path: &str) -> PyResult<()> {
    if let Some(parent) = Path::new(path).parent() {
        if !parent.as_os_str().is_empty() {
            fs::create_dir_all(parent)
                .map_err(|error| PyRuntimeError::new_err(error.to_string()))?;
        }
    }
    Ok(())
}

fn read_jsonl_values(path: &str) -> Vec<Value> {
    let bytes = match fs::read(path) {
        Ok(bytes) => bytes,
        Err(_) => return Vec::new(),
    };
    let mut values = Vec::new();
    for line in bytes.split(|byte| *byte == b'\n') {
        let line = if line.ends_with(b"\r") {
            &line[..line.len() - 1]
        } else {
            line
        };
        let Ok(text) = std::str::from_utf8(line) else {
            continue;
        };
        if text.trim().is_empty() {
            continue;
        }
        if let Ok(value) = serde_json::from_str::<Value>(text) {
            values.push(value);
        }
    }
    values
}

fn append_jsonl(path: &str, value: &Value) -> PyResult<()> {
    ensure_parent(path)?;
    let text =
        serde_json::to_string(value).map_err(|error| PyRuntimeError::new_err(error.to_string()))?;
    let mut file = OpenOptions::new()
        .create(true)
        .append(true)
        .open(path)
        .map_err(|error| PyRuntimeError::new_err(error.to_string()))?;
    file.write_all(text.as_bytes())
        .and_then(|_| file.write_all(JSONL_NEWLINE))
        .map_err(|error| PyRuntimeError::new_err(error.to_string()))
}

fn write_jsonl(path: &str, entries: &[Value]) -> PyResult<()> {
    ensure_parent(path)?;
    let temp = format!("{path}.tmp");
    let mut data = Vec::new();
    for entry in entries {
        let text = serde_json::to_string(entry)
            .map_err(|error| PyRuntimeError::new_err(error.to_string()))?;
        data.extend_from_slice(text.as_bytes());
        data.extend_from_slice(JSONL_NEWLINE);
    }
    if let Err(error) = fs::write(&temp, &data) {
        let _ = fs::remove_file(&temp);
        return Err(PyRuntimeError::new_err(error.to_string()));
    }
    if let Err(error) = fs::rename(&temp, path) {
        let _ = fs::remove_file(&temp);
        return Err(PyRuntimeError::new_err(error.to_string()));
    }
    Ok(())
}

fn remove_file_quietly(path: &str) {
    let _ = fs::remove_file(path);
}

fn json_array(values: Vec<Value>) -> PyResult<String> {
    serde_json::to_string(&Value::Array(values))
        .map_err(|error| PyRuntimeError::new_err(error.to_string()))
}

// --- shared record helpers --------------------------------------------------

fn list_of_strings(value: Option<&Value>) -> Vec<String> {
    match value.and_then(Value::as_array) {
        Some(items) => items.iter().map(py_str).collect(),
        None => Vec::new(),
    }
}

pub(crate) fn puzzle_key(puzzle: &Value) -> String {
    let puzzle_id = str_or_empty(puzzle.get("id"));
    if !puzzle_id.is_empty() {
        return puzzle_id;
    }
    let fen = str_or_empty(puzzle.get("fen"));
    let moves = list_of_strings(puzzle.get("moves")).join(" ");
    if fen.is_empty() && moves.is_empty() {
        String::new()
    } else {
        format!("{fen}|{moves}")
    }
}

fn result_is_solved(entry: &Value) -> bool {
    entry.get("result").and_then(Value::as_str) == Some("solved")
}

fn entry_key(entry: &Value) -> String {
    let key = str_or_empty(entry.get("key"));
    if key.is_empty() {
        str_or_empty(entry.get("puzzle_id"))
    } else {
        key
    }
}

fn average(values: &[i64]) -> Option<i64> {
    if values.is_empty() {
        return None;
    }
    let total: i64 = values.iter().sum();
    Some((total as f64 / values.len() as f64).round_ties_even() as i64)
}

// --- practice attempts ------------------------------------------------------

#[pyfunction]
#[pyo3(signature = (path, puzzle_json, result, source_id, duration_ms, hinted, rated, created_at))]
#[allow(clippy::too_many_arguments)]
pub fn record_attempt(
    path: &str,
    puzzle_json: &str,
    result: &str,
    source_id: &str,
    duration_ms: i64,
    hinted: bool,
    rated: bool,
    created_at: &str,
) -> PyResult<Option<String>> {
    let puzzle: Value = match serde_json::from_str(puzzle_json) {
        Ok(value) => value,
        Err(_) => return Ok(None),
    };
    if !puzzle.is_object() {
        return Ok(None);
    }
    let key = puzzle_key(&puzzle);
    if key.is_empty() {
        return Ok(None);
    }
    let entry = json!({
        "key": key,
        "puzzle_id": str_or_empty(puzzle.get("id")),
        "fen": str_or_empty(puzzle.get("fen")),
        "moves": list_of_strings(puzzle.get("moves")),
        "rating": puzzle.get("rating").and_then(py_int),
        "themes": list_of_strings(puzzle.get("themes")),
        "opponent_first": puzzle.get("opponent_first").map(py_truthy).unwrap_or(false),
        "source_id": source_id,
        "result": if result == "solved" { "solved" } else { "failed" },
        "hinted": hinted,
        "rated": rated,
        "duration_ms": duration_ms.max(0),
        "created_at": created_at,
    });
    append_jsonl(path, &entry)?;
    Ok(Some(serde_json::to_string(&entry).map_err(|error| {
        PyRuntimeError::new_err(error.to_string())
    })?))
}

#[pyfunction]
#[pyo3(signature = (path, since=None))]
pub fn load_attempts(path: &str, since: Option<&str>) -> PyResult<String> {
    let since = match since {
        Some(text) => Some(
            parse_timestamp_str(text)
                .ok_or_else(|| PyValueError::new_err("invalid since timestamp"))?
                .with_timezone(&Utc),
        ),
        None => None,
    };
    let mut result = Vec::new();
    for value in read_jsonl_values(path) {
        if !value.is_object() {
            continue;
        }
        if let Some(since) = since {
            let Some(created) =
                parse_timestamp(value.get("created_at")).map(|date| date.with_timezone(&Utc))
            else {
                continue;
            };
            if created < since {
                continue;
            }
        }
        result.push(value);
    }
    json_array(result)
}

#[pyfunction]
pub fn clear_attempts(path: &str) -> bool {
    remove_file_quietly(path);
    true
}

#[pyfunction]
pub fn mistake_puzzles(path: &str) -> PyResult<String> {
    let mut latest: HashMap<String, (usize, Value)> = HashMap::new();
    for (order, entry) in read_jsonl_values(path).into_iter().enumerate() {
        if !entry.is_object() {
            continue;
        }
        let key = str_or_empty(entry.get("key"));
        let key = if key.is_empty() {
            str_or_empty(entry.get("puzzle_id"))
        } else {
            key
        };
        if key.is_empty() {
            continue;
        }
        latest.insert(key, (order, entry));
    }
    let mut ordered: Vec<(usize, Value)> = latest.into_values().collect();
    ordered.sort_by(|left, right| right.0.cmp(&left.0));
    let mut result = Vec::new();
    for (_, entry) in ordered {
        if entry.get("result").and_then(Value::as_str) != Some("failed") {
            continue;
        }
        let fen = str_or_empty(entry.get("fen"));
        let moves = list_of_strings(entry.get("moves"));
        if fen.is_empty() || moves.is_empty() {
            continue;
        }
        result.push(json!({
            "id": str_or_empty(entry.get("puzzle_id")),
            "fen": fen,
            "moves": moves,
            "rating": entry.get("rating").cloned().unwrap_or(Value::Null),
            "themes": list_of_strings(entry.get("themes")),
            "opponent_first": entry.get("opponent_first").map(py_truthy).unwrap_or(false),
        }));
    }
    json_array(result)
}

#[pyfunction]
#[pyo3(signature = (path, now, days=None))]
pub fn attempt_summary(path: &str, now: &str, days: Option<i64>) -> PyResult<String> {
    let now = parse_timestamp_str(now)
        .ok_or_else(|| PyValueError::new_err("invalid now timestamp"))?
        .with_timezone(&Utc);
    let since = days
        .filter(|value| *value != 0)
        .map(|days| now - Duration::days(days));
    let attempts: Vec<Value> = read_jsonl_values(path)
        .into_iter()
        .filter(Value::is_object)
        .filter(|entry| match since {
            Some(since) => parse_timestamp(entry.get("created_at"))
                .map(|created| created.with_timezone(&Utc) >= since)
                .unwrap_or(false),
            None => true,
        })
        .collect();

    let mut attempted: HashSet<String> = HashSet::new();
    let mut solved_keys: HashSet<String> = HashSet::new();
    let mut session_solved = 0i64;
    let mut runtime: Vec<i64> = Vec::new();
    let mut solved_ratings: Vec<i64> = Vec::new();
    let mut failed_ratings: Vec<i64> = Vec::new();
    let mut themes: HashMap<String, (i64, i64)> = HashMap::new();
    let mut active_days: HashSet<NaiveDate> = HashSet::new();

    for entry in &attempts {
        let is_solved = result_is_solved(entry);
        let key = entry_key(entry);
        if !key.is_empty() {
            attempted.insert(key.clone());
            if is_solved {
                solved_keys.insert(key);
            }
        }
        if is_solved {
            session_solved += 1;
        }
        if let Some(rating) = to_int(entry.get("rating")) {
            if is_solved {
                solved_ratings.push(rating);
            } else {
                failed_ratings.push(rating);
            }
        }
        if let Some(duration) = to_int(entry.get("duration_ms")) {
            runtime.push(duration.max(0));
        }
        if let Some(created) = parse_timestamp(entry.get("created_at")) {
            active_days.insert(created.date_naive());
        }
        for theme in list_of_strings(entry.get("themes")) {
            let bucket = themes.entry(theme).or_insert((0, 0));
            bucket.0 += 1;
            if is_solved {
                bucket.1 += 1;
            }
        }
    }

    let total = attempts.len() as i64;
    let (streak, best_streak) = {
        let mut streak = 0i64;
        for entry in attempts.iter().rev() {
            if !result_is_solved(entry) {
                break;
            }
            streak += 1;
        }
        let mut best = 0i64;
        let mut running = 0i64;
        for entry in &attempts {
            if result_is_solved(entry) {
                running += 1;
                best = best.max(running);
            } else {
                running = 0;
            }
        }
        (streak, best)
    };

    let mut theme_rows: Vec<Value> = themes
        .into_iter()
        .map(|(theme, (attempts, solved))| {
            let accuracy = (100.0 * solved as f64 / attempts as f64).round_ties_even() as i64;
            json!({
                "theme": theme,
                "attempts": attempts,
                "solved": solved,
                "accuracy": accuracy,
            })
        })
        .collect();
    theme_rows.sort_by(|left, right| {
        let left_attempts = left["attempts"].as_i64().unwrap_or(0);
        let right_attempts = right["attempts"].as_i64().unwrap_or(0);
        right_attempts.cmp(&left_attempts).then_with(|| {
            left["theme"]
                .as_str()
                .unwrap_or("")
                .cmp(right["theme"].as_str().unwrap_or(""))
        })
    });

    let recent: Vec<Value> = attempts.iter().rev().take(30).cloned().collect();
    let summary = json!({
        "attempts": total,
        "solved": session_solved,
        "failed": total - session_solved,
        "accuracy": if total == 0 { 0 } else { (100.0 * session_solved as f64 / total as f64).round_ties_even() as i64 },
        "unique_attempted": attempted.len() as i64,
        "unique_solved": solved_keys.len() as i64,
        "retryable": attempted.difference(&solved_keys).count() as i64,
        "streak": streak,
        "best_streak": best_streak,
        "solved_avg_rating": average(&solved_ratings),
        "failed_avg_rating": average(&failed_ratings),
        "avg_duration_ms": average(&runtime),
        "active_days": active_days.len() as i64,
        "themes": theme_rows,
        "recent": recent,
    });
    serde_json::to_string(&summary).map_err(|error| PyRuntimeError::new_err(error.to_string()))
}

// --- online outbox ----------------------------------------------------------

fn outbox_entry(value: &Value, now: &str) -> Option<Value> {
    if !value.is_object() {
        return None;
    }
    let puzzle_id = str_or_empty(value.get("puzzle_id"));
    let result = value.get("result")?.as_str()?;
    if result != "solved" && result != "failed" {
        return None;
    }
    let client_attempt_id = str_or_empty(value.get("client_attempt_id"));
    if puzzle_id.is_empty() || client_attempt_id.is_empty() {
        return None;
    }
    let client_attempt_id = client_attempt_id.chars().take(64).collect::<String>();
    let duration = value
        .get("duration_ms")
        .and_then(py_int)
        .map(|value| value.max(0))
        .unwrap_or(0);
    let rated = match value.get("rated") {
        None => true,
        Some(rated) => py_truthy(rated),
    };
    let created_at = {
        let text = str_or_empty(value.get("created_at"));
        if text.is_empty() {
            now.to_owned()
        } else {
            text
        }
    };
    let account = str_or_empty(value.get("account")).to_lowercase();
    Some(json!({
        "puzzle_id": puzzle_id,
        "result": result,
        "duration_ms": duration,
        "hinted": value.get("hinted").map(py_truthy).unwrap_or(false),
        "rated": rated,
        "client_attempt_id": client_attempt_id,
        "account": account,
        "account_id": str_or_empty(value.get("account_id")),
        "server_url": str_or_empty(value.get("server_url")),
        "created_at": created_at,
    }))
}

fn load_outbox_entries(path: &str, now: &str) -> Vec<Value> {
    let mut seen: HashSet<String> = HashSet::new();
    let mut result = Vec::new();
    for value in read_jsonl_values(path) {
        let Some(entry) = outbox_entry(&value, now) else {
            continue;
        };
        let attempt_id = entry["client_attempt_id"].as_str().unwrap_or("").to_owned();
        if !seen.insert(attempt_id) {
            continue;
        }
        result.push(entry);
    }
    result
}

#[pyfunction]
pub fn load_outbox(path: &str, now: &str) -> PyResult<String> {
    json_array(load_outbox_entries(path, now))
}

#[pyfunction]
pub fn append_outbox(path: &str, entry_json: &str, now: &str) -> PyResult<bool> {
    let value: Value = match serde_json::from_str(entry_json) {
        Ok(value) => value,
        Err(_) => return Ok(false),
    };
    let Some(payload) = outbox_entry(&value, now) else {
        return Ok(false);
    };
    let mut entries = load_outbox_entries(path, now);
    let attempt_id = payload["client_attempt_id"].as_str().unwrap_or("");
    if entries
        .iter()
        .any(|entry| entry["client_attempt_id"].as_str() == Some(attempt_id))
    {
        return Ok(false);
    }
    entries.push(payload);
    write_jsonl(path, &entries)?;
    Ok(true)
}

#[pyfunction]
pub fn remove_outbox(path: &str, client_attempt_id: &str, now: &str) -> PyResult<bool> {
    let attempt_id = client_attempt_id.trim();
    if attempt_id.is_empty() {
        return Ok(false);
    }
    let entries = load_outbox_entries(path, now);
    let remaining: Vec<Value> = entries
        .iter()
        .filter(|entry| entry["client_attempt_id"].as_str() != Some(attempt_id))
        .cloned()
        .collect();
    if remaining.len() == entries.len() {
        return Ok(false);
    }
    write_jsonl(path, &remaining)?;
    Ok(true)
}

#[pyfunction]
pub fn clear_outbox(path: &str) -> bool {
    remove_file_quietly(path);
    true
}

#[pyfunction]
pub fn attach_outbox_account_id(
    path: &str,
    account_id: &str,
    username: &str,
    now: &str,
) -> PyResult<usize> {
    let account_id = account_id.trim();
    if account_id.is_empty() {
        return Ok(0);
    }
    let username = username.trim().to_lowercase();
    let mut entries = load_outbox_entries(path, now);
    let mut changed = 0usize;
    for entry in &mut entries {
        let Some(object) = entry.as_object_mut() else {
            continue;
        };
        if object
            .get("account_id")
            .and_then(Value::as_str)
            .is_some_and(|value| !value.is_empty())
        {
            continue;
        }
        let entry_account = object
            .get("account")
            .and_then(Value::as_str)
            .unwrap_or("")
            .to_owned();
        if !username.is_empty() {
            if entry_account != username {
                continue;
            }
        } else if !entry_account.is_empty() {
            continue;
        }
        object.insert(
            "account_id".to_owned(),
            Value::String(account_id.to_owned()),
        );
        changed += 1;
    }
    if changed > 0 {
        write_jsonl(path, &entries)?;
    }
    Ok(changed)
}

#[cfg(test)]
mod tests {
    use super::{
        average, outbox_entry, parse_timestamp_str, py_int, py_int_from_str, py_str, to_int,
    };
    use serde_json::json;

    #[test]
    fn python_int_strings() {
        assert_eq!(py_int_from_str(" 12 "), Some(12));
        assert_eq!(py_int_from_str("-3"), Some(-3));
        assert_eq!(py_int_from_str("1_000"), Some(1000));
        assert_eq!(py_int_from_str("1__0"), None);
        assert_eq!(py_int_from_str("_1"), None);
        assert_eq!(py_int_from_str("1_"), None);
        assert_eq!(py_int_from_str("12.0"), None);
        assert_eq!(py_int_from_str("+7"), Some(7));
    }

    #[test]
    fn python_int_values() {
        assert_eq!(py_int(&json!(12.9)), Some(12));
        assert_eq!(py_int(&json!(-12.9)), Some(-12));
        assert_eq!(py_int(&json!(true)), Some(1));
        assert_eq!(py_int(&json!("8")), Some(8));
        assert_eq!(py_int(&json!("8.0")), None);
        assert_eq!(to_int(Some(&json!(12.0))), None);
        assert_eq!(to_int(Some(&json!(12))), Some(12));
    }

    #[test]
    fn timestamps_accept_common_forms() {
        let offset = parse_timestamp_str("2026-12-09T08:57:14+00:00").unwrap();
        let zulu = parse_timestamp_str("2026-12-09T08:57:14Z").unwrap();
        let naive = parse_timestamp_str("2026-12-09T08:57:14").unwrap();
        let date = parse_timestamp_str("2026-12-09").unwrap();
        assert_eq!(offset.timestamp(), zulu.timestamp());
        assert_eq!(offset.timestamp(), naive.timestamp());
        assert_eq!(
            date.timestamp(),
            offset.timestamp() - 8 * 3600 - 57 * 60 - 14
        );
    }

    #[test]
    fn outbox_entry_normalizes_python_style() {
        let entry = outbox_entry(
            &json!({
                "puzzle_id": " p1 ",
                "result": "solved",
                "client_attempt_id": "x".repeat(80),
                "account": "Player_One",
                "duration_ms": "15",
            }),
            "2026-12-09T08:57:14+00:00",
        )
        .unwrap();
        assert_eq!(entry["puzzle_id"], "p1");
        assert_eq!(entry["account"], "player_one");
        assert_eq!(entry["duration_ms"], 15);
        assert!(entry["rated"].as_bool().unwrap());
        assert_eq!(entry["client_attempt_id"].as_str().unwrap().len(), 64);
        assert_eq!(entry["created_at"], "2026-12-09T08:57:14+00:00");
    }

    #[test]
    fn averages_use_ties_to_even() {
        assert_eq!(average(&[1, 2]), Some(2));
        assert_eq!(average(&[1, 4]), Some(2));
        assert_eq!(average(&[3, 4]), Some(4));
        assert_eq!(average(&[]), None);
    }

    #[test]
    fn py_str_matches_simple_python_values() {
        assert_eq!(py_str(&json!(null)), "None");
        assert_eq!(py_str(&json!(true)), "True");
        assert_eq!(py_str(&json!(12)), "12");
    }
}
