use std::collections::BTreeSet;
use std::fs;
use std::path::Path;

use chrono::Utc;
use pyo3::exceptions::{PyRuntimeError, PyValueError};
use pyo3::prelude::*;
use serde_json::{Map, Value};

use crate::practice::{puzzle_key, py_int};

// --- file helpers -----------------------------------------------------------

fn backup_corrupt(path: &str) {
    let stamp = Utc::now().format("%Y%m%dT%H%M%S").to_string();
    let _ = fs::rename(path, format!("{path}.corrupt-{stamp}"));
}

fn read_json_default(path: &str, default: Value) -> Value {
    let bytes = match fs::read(path) {
        Ok(bytes) => bytes,
        Err(_) => return default,
    };
    match serde_json::from_slice::<Value>(&bytes) {
        Ok(value) => value,
        Err(_) => {
            backup_corrupt(path);
            default
        }
    }
}

fn write_json_atomic(path: &str, value: &Value) -> PyResult<()> {
    if let Some(parent) = Path::new(path).parent() {
        if !parent.as_os_str().is_empty() {
            fs::create_dir_all(parent)
                .map_err(|error| PyRuntimeError::new_err(error.to_string()))?;
        }
    }
    let temp = format!("{path}.tmp");
    let text = serde_json::to_string_pretty(value)
        .map_err(|error| PyRuntimeError::new_err(error.to_string()))?;
    if let Err(error) = fs::write(&temp, text.as_bytes()) {
        let _ = fs::remove_file(&temp);
        return Err(PyRuntimeError::new_err(error.to_string()));
    }
    if let Err(error) = fs::rename(&temp, path) {
        let _ = fs::remove_file(&temp);
        return Err(PyRuntimeError::new_err(error.to_string()));
    }
    Ok(())
}

fn json_text(value: &Value) -> PyResult<String> {
    serde_json::to_string(value).map_err(|error| PyRuntimeError::new_err(error.to_string()))
}

fn load_index_value(path: &str) -> Value {
    let value = read_json_default(path, Value::Array(Vec::new()));
    if value.is_array() {
        value
    } else {
        Value::Array(Vec::new())
    }
}

fn load_progress_value(path: &str) -> Value {
    let value = read_json_default(path, Value::Object(Map::new()));
    if value.is_object() {
        value
    } else {
        Value::Object(Map::new())
    }
}

// --- collection catalog -----------------------------------------------------

#[pyfunction]
pub fn load_index(path: &str) -> PyResult<String> {
    json_text(&load_index_value(path))
}

#[pyfunction]
pub fn save_index(path: &str, entries_json: &str) -> PyResult<()> {
    let value: Value = serde_json::from_str(entries_json)
        .map_err(|error| PyValueError::new_err(error.to_string()))?;
    if !value.is_array() {
        return Err(PyValueError::new_err("index entries must be a list"));
    }
    write_json_atomic(path, &value)
}

#[pyfunction]
pub fn add_index_entry(path: &str, entry_json: &str) -> PyResult<()> {
    let entry: Value = serde_json::from_str(entry_json)
        .map_err(|error| PyValueError::new_err(error.to_string()))?;
    let mut index = load_index_value(path);
    if let Some(entries) = index.as_array_mut() {
        entries.push(entry);
    }
    write_json_atomic(path, &index)
}

#[pyfunction]
pub fn remove_index_entry(path: &str, collection_id: &str) -> PyResult<Option<String>> {
    let index = load_index_value(path);
    let Some(entries) = index.as_array() else {
        return Ok(None);
    };
    let mut keep = Vec::with_capacity(entries.len());
    let mut removed: Option<&Value> = None;
    for entry in entries {
        let matches = removed.is_none()
            && entry
                .get("id")
                .and_then(Value::as_str)
                .is_some_and(|id| id == collection_id);
        if matches {
            removed = Some(entry);
        } else {
            keep.push(entry.clone());
        }
    }
    let Some(removed) = removed else {
        return Ok(None);
    };
    write_json_atomic(path, &Value::Array(keep))?;
    Ok(Some(json_text(removed)?))
}

// --- progress ---------------------------------------------------------------

#[pyfunction]
pub fn load_progress(path: &str) -> PyResult<String> {
    json_text(&load_progress_value(path))
}

#[pyfunction]
pub fn save_progress(path: &str, progress_json: &str) -> PyResult<()> {
    let value: Value = serde_json::from_str(progress_json)
        .map_err(|error| PyValueError::new_err(error.to_string()))?;
    write_json_atomic(path, &value)
}

#[pyfunction]
pub fn solved_indices(path: &str, collection_id: &str) -> PyResult<String> {
    let progress = load_progress_value(path);
    let mut result: BTreeSet<i64> = BTreeSet::new();
    if let Some(raw) = progress.get(collection_id).and_then(Value::as_array) {
        for value in raw {
            if let Some(index) = py_int(value) {
                result.insert(index);
            }
        }
    }
    let values: Vec<Value> = result.into_iter().map(Value::from).collect();
    json_text(&Value::Array(values))
}

#[pyfunction]
pub fn mark_solved(path: &str, collection_id: &str, index: i64) -> PyResult<()> {
    if collection_id.is_empty() {
        return Ok(());
    }
    let mut progress = load_progress_value(path);
    let mut values: BTreeSet<i64> = BTreeSet::new();
    if let Some(raw) = progress.get(collection_id).and_then(Value::as_array) {
        for value in raw {
            if let Some(existing) = py_int(value) {
                values.insert(existing);
            }
        }
    }
    values.insert(index);
    let solved: Vec<Value> = values.into_iter().map(Value::from).collect();
    if let Some(object) = progress.as_object_mut() {
        object.insert(collection_id.to_owned(), Value::Array(solved));
    }
    write_json_atomic(path, &progress)
}

#[pyfunction]
pub fn clear_progress(path: &str, collection_id: &str) -> PyResult<bool> {
    let mut progress = load_progress_value(path);
    let Some(object) = progress.as_object_mut() else {
        return Ok(false);
    };
    let existed = object.remove(collection_id).is_some();
    if existed {
        write_json_atomic(path, &progress)?;
    }
    Ok(existed)
}

#[pyfunction]
pub fn mark_solved_key(path: &str, collection_id: &str, key: &str) -> PyResult<()> {
    let key = key.trim();
    if collection_id.is_empty() || key.is_empty() {
        return Ok(());
    }
    let mut progress = load_progress_value(path);
    let mut values: BTreeSet<String> = BTreeSet::new();
    let mut legacy: Vec<Value> = Vec::new();
    if let Some(raw) = progress.get(collection_id).and_then(Value::as_array) {
        for value in raw {
            match value {
                Value::String(text) => {
                    if !text.is_empty() {
                        values.insert(text.clone());
                    }
                }
                other => legacy.push(other.clone()),
            }
        }
    }
    values.insert(key.to_owned());
    let mut merged: Vec<Value> = values.into_iter().map(Value::String).collect();
    merged.extend(legacy);
    if let Some(object) = progress.as_object_mut() {
        object.insert(collection_id.to_owned(), Value::Array(merged));
    }
    write_json_atomic(path, &progress)
}

fn collection_key_at(file: &str, index: i64) -> Option<String> {
    if index < 0 {
        return None;
    }
    let bytes = fs::read(file).ok()?;
    let mut position = 0i64;
    for line in bytes.split(|byte| *byte == b'\n') {
        let line = if line.ends_with(b"\r") {
            &line[..line.len() - 1]
        } else {
            line
        };
        if line.iter().all(|byte| byte.is_ascii_whitespace()) {
            continue;
        }
        if position == index {
            let text = std::str::from_utf8(line).ok()?;
            let value = serde_json::from_str::<Value>(text).ok()?;
            if value.is_object() {
                return Some(puzzle_key(&value));
            }
            return None;
        }
        position += 1;
    }
    None
}

#[pyfunction]
pub fn solved_keys(path: &str, collection_id: &str, collection_file: &str) -> PyResult<String> {
    let mut progress = load_progress_value(path);
    let Some(raw) = progress
        .get(collection_id)
        .and_then(Value::as_array)
        .cloned()
    else {
        return json_text(&Value::Array(Vec::new()));
    };
    let mut keys: BTreeSet<String> = BTreeSet::new();
    let mut legacy: Vec<i64> = Vec::new();
    for value in raw {
        match value {
            Value::String(text) => {
                if !text.is_empty() {
                    keys.insert(text);
                }
            }
            other => {
                if let Some(index) = py_int(&other) {
                    legacy.push(index);
                }
            }
        }
    }
    if !legacy.is_empty() {
        let mut unresolved: Vec<i64> = Vec::new();
        for index in &legacy {
            match collection_key_at(collection_file, *index) {
                Some(key) if !key.is_empty() => {
                    keys.insert(key);
                }
                _ => unresolved.push(*index),
            }
        }
        let mut merged: Vec<Value> = keys.iter().cloned().map(Value::String).collect();
        merged.extend(unresolved.iter().map(|index| Value::from(*index)));
        if let Some(object) = progress.as_object_mut() {
            object.insert(collection_id.to_owned(), Value::Array(merged));
        }
        write_json_atomic(path, &progress)?;
    }
    let values: Vec<Value> = keys.into_iter().map(Value::String).collect();
    json_text(&Value::Array(values))
}

#[cfg(test)]
mod tests {
    use super::{collection_key_at, solved_keys};
    use std::fs;
    use std::path::PathBuf;

    fn temp_path(name: &str) -> PathBuf {
        let mut path = std::env::temp_dir();
        path.push(format!(
            "checkpause-puzzle-lib-{}-{name}",
            std::process::id()
        ));
        path
    }

    #[test]
    fn reads_indexed_collection_keys() {
        let path = temp_path("collection.jsonl");
        fs::write(
            &path,
            "{\"id\":\"p1\"}\n\n{\"fen\":\"f\",\"moves\":[\"e2e4\"]}\n",
        )
        .unwrap();
        assert_eq!(
            collection_key_at(path.to_str().unwrap(), 0).as_deref(),
            Some("p1")
        );
        assert_eq!(
            collection_key_at(path.to_str().unwrap(), 1).as_deref(),
            Some("f|e2e4")
        );
        assert_eq!(collection_key_at(path.to_str().unwrap(), 2), None);
        let _ = fs::remove_file(path);
    }

    #[test]
    fn migrates_legacy_indices_and_keeps_unresolved_ones() {
        let base = temp_path("migrate");
        let _ = fs::remove_dir_all(&base);
        fs::create_dir_all(&base).unwrap();
        let collection = base.join("collection.jsonl");
        fs::write(&collection, "{\"id\":\"p1\"}\n{\"id\":\"p2\"}\n").unwrap();
        let progress = base.join("progress.json");
        fs::write(&progress, "{\"c1\":[0,5]}").unwrap();
        let keys = solved_keys(
            progress.to_str().unwrap(),
            "c1",
            collection.to_str().unwrap(),
        )
        .unwrap();
        assert_eq!(keys, "[\"p1\"]");
        let saved = fs::read_to_string(&progress).unwrap();
        assert!(saved.contains("\"p1\""));
        assert!(saved.contains('5'));
        let _ = fs::remove_dir_all(base);
    }
}
