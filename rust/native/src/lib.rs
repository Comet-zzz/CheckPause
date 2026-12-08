use std::collections::HashMap;
use std::fs::{self, File};
use std::io::{BufWriter, Write};

use csv::{ReaderBuilder, StringRecord};
use pyo3::exceptions::{PyIOError, PyRuntimeError};
use pyo3::prelude::*;
use serde::Serialize;

#[cfg(windows)]
const JSONL_NEWLINE: &[u8] = b"\r\n";
#[cfg(not(windows))]
const JSONL_NEWLINE: &[u8] = b"\n";

#[derive(Serialize)]
struct Puzzle {
    id: String,
    fen: String,
    moves: Vec<String>,
    rating: Option<i64>,
    themes: Vec<String>,
    opponent_first: bool,
}

fn csv_column(headers: &StringRecord, name: &str) -> Option<usize> {
    headers
        .iter()
        .enumerate()
        .filter_map(|(index, header)| {
            (header.strip_prefix('\u{feff}').unwrap_or(header) == name).then_some(index)
        })
        .last()
}

fn csv_value(record: &StringRecord, column: Option<usize>) -> &str {
    column.and_then(|index| record.get(index)).unwrap_or("")
}

fn parse_rating(value: &str) -> Option<i64> {
    let value = value.trim();
    if value.is_empty() {
        return None;
    }
    let bytes = value.as_bytes();
    for (index, byte) in bytes.iter().enumerate() {
        if *byte == b'_'
            && (index == 0
                || index + 1 == bytes.len()
                || !bytes[index - 1].is_ascii_digit()
                || !bytes[index + 1].is_ascii_digit())
        {
            return None;
        }
    }
    value.replace('_', "").parse().ok()
}

#[pyfunction]
fn import_csv(
    py: Python<'_>,
    source: &str,
    target: &str,
    progress: Py<PyAny>,
    should_stop: Py<PyAny>,
) -> PyResult<Option<usize>> {
    let mut reader = match ReaderBuilder::new().flexible(true).from_path(source) {
        Ok(reader) => reader,
        Err(error) => {
            return Err(PyIOError::new_err(error.to_string()));
        }
    };
    let headers = match reader.headers() {
        Ok(headers) => headers.clone(),
        Err(_) => return Ok(None),
    };
    let id_column = csv_column(&headers, "PuzzleId");
    let fen_column = csv_column(&headers, "FEN");
    let moves_column = csv_column(&headers, "Moves");
    let rating_column = csv_column(&headers, "Rating");
    let themes_column = csv_column(&headers, "Themes");
    let output = File::create(target).map_err(|error| PyIOError::new_err(error.to_string()))?;
    let mut output = BufWriter::new(output);
    let mut count = 0usize;

    for row in reader.records() {
        let row = match row {
            Ok(row) => row,
            Err(_) => {
                drop(output);
                let _ = fs::remove_file(target);
                return Ok(None);
            }
        };
        let fen = csv_value(&row, fen_column).trim();
        let moves: Vec<String> = csv_value(&row, moves_column)
            .split_whitespace()
            .map(str::to_owned)
            .collect();
        if fen.is_empty() || moves.is_empty() {
            continue;
        }
        if should_stop.call0(py)?.extract::<bool>(py)? {
            drop(output);
            let _ = fs::remove_file(target);
            return Err(PyRuntimeError::new_err("cancelled"));
        }

        let puzzle = Puzzle {
            id: csv_value(&row, id_column).trim().to_owned(),
            fen: fen.to_owned(),
            moves,
            rating: parse_rating(csv_value(&row, rating_column)),
            themes: csv_value(&row, themes_column)
                .split_whitespace()
                .map(str::to_owned)
                .collect(),
            opponent_first: true,
        };
        serde_json::to_writer(&mut output, &puzzle)
            .map_err(|error| PyRuntimeError::new_err(error.to_string()))?;
        output
            .write_all(JSONL_NEWLINE)
            .map_err(|error| PyIOError::new_err(error.to_string()))?;
        count += 1;
        if count % 200 == 0 {
            progress.call1(py, (count,))?;
        }
    }
    output
        .flush()
        .map_err(|error| PyIOError::new_err(error.to_string()))?;
    Ok(Some(count))
}

fn parse_header(line: &str) -> Option<(String, String)> {
    let line = line.trim();
    let body = line.strip_prefix('[')?.strip_suffix(']')?.trim();
    let key_end = body.find(char::is_whitespace)?;
    let key = &body[..key_end];
    if key.is_empty()
        || !key
            .chars()
            .all(|character| character.is_ascii_alphanumeric() || character == '_')
    {
        return None;
    }
    let value = body[key_end..].trim_start();
    let mut chars = value.chars();
    if chars.next()? != '"' {
        return None;
    }

    let mut parsed = String::new();
    let mut escaped = false;
    let mut closing_index = None;
    for (index, character) in chars.enumerate() {
        if escaped {
            parsed.push(character);
            escaped = false;
        } else if character == '\\' {
            escaped = true;
        } else if character == '"' {
            closing_index = Some(index);
            break;
        } else {
            parsed.push(character);
        }
    }
    if escaped {
        parsed.push('\\');
    }
    let closing_index = closing_index?;
    let tail: String = value.chars().skip(closing_index + 2).collect();
    if !tail.trim().is_empty() {
        return None;
    }
    Some((key.to_owned(), parsed))
}

fn update_movetext_state(line: &str, in_comment: &mut bool, variation_depth: &mut usize) -> bool {
    let mut semicolon_comment = false;
    for character in line.chars() {
        if semicolon_comment {
            continue;
        }
        if *in_comment {
            if character == '}' {
                *in_comment = false;
            }
            continue;
        }
        match character {
            '{' => *in_comment = true,
            '}' => return false,
            ';' => semicolon_comment = true,
            '(' => *variation_depth += 1,
            ')' => {
                if *variation_depth == 0 {
                    return false;
                }
                *variation_depth -= 1;
            }
            _ => {}
        }
    }
    true
}

fn scan_headers(text: &str) -> Option<Vec<(usize, usize, HashMap<String, String>)>> {
    let mut games = Vec::new();
    let mut headers = HashMap::new();
    let mut game_start = 0usize;
    let mut char_offset = 0usize;
    let mut header_block = true;
    let mut has_header = false;
    let mut in_comment = false;
    let mut variation_depth = 0usize;

    for line in text.split_inclusive('\n') {
        let content = line.trim_end_matches(&['\r', '\n'][..]);
        let at_top_level = !in_comment && variation_depth == 0;
        if at_top_level {
            if let Some((key, value)) = parse_header(content) {
                if !header_block {
                    if headers.is_empty() {
                        return None;
                    }
                    games.push((game_start, char_offset, headers));
                    headers = HashMap::new();
                    game_start = char_offset;
                    header_block = true;
                }
                headers.insert(key, value);
                has_header = true;
                char_offset += line.chars().count();
                continue;
            }
            if content.trim_start().starts_with('[') {
                return None;
            }
        }

        if header_block && !content.trim().is_empty() {
            header_block = false;
        }
        if !update_movetext_state(content, &mut in_comment, &mut variation_depth) {
            return None;
        }
        char_offset += line.chars().count();
    }

    if in_comment || variation_depth != 0 || !has_header {
        return None;
    }
    games.push((game_start, text.chars().count(), headers));
    Some(games)
}

#[pyfunction]
fn scan_pgn_games(text: &str) -> Option<Vec<(usize, usize, HashMap<String, String>)>> {
    scan_headers(text)
}

#[pymodule]
fn _checkpause_native(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(import_csv, module)?)?;
    module.add_function(wrap_pyfunction!(scan_pgn_games, module)?)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{parse_header, scan_headers};

    #[test]
    fn parses_escaped_headers() {
        assert_eq!(
            parse_header(r#"[Event "A \"quoted\" event"]"#),
            Some(("Event".to_owned(), "A \"quoted\" event".to_owned()))
        );
    }

    #[test]
    fn finds_game_boundaries_without_splitting_comments_or_variations() {
        let text = concat!(
            "[Event \"First\"]\n\n",
            "1. e4 {comment\n[NotAGame \"inside comment\"]} ",
            "(1. d4 [also-not-a-tag]) e5 *\n\n",
            "[Event \"Second\"]\n\n",
            "1. d4 d5 *\n"
        );
        let games = scan_headers(text).unwrap();
        assert_eq!(games.len(), 2);
        assert_eq!(games[0].2["Event"], "First");
        assert_eq!(games[1].2["Event"], "Second");
    }

    #[test]
    fn offsets_count_characters_not_utf8_bytes() {
        let text = "[Event \"中文\"]\n\n1. e4 *\n\n[Event \"下一盘\"]\n\n1. d4 *";
        let games = scan_headers(text).unwrap();
        let (start, end, _) = games[0];
        let chars: Vec<char> = text.chars().collect();
        let slice: String = chars[start..end].iter().collect();
        assert_eq!(slice, "[Event \"中文\"]\n\n1. e4 *\n\n");
    }

    #[test]
    fn leaves_headerless_or_malformed_games_to_python() {
        assert!(scan_headers("1. e4 e5 *").is_none());
        assert!(scan_headers("[Event \"broken\n\n1. e4 *").is_none());
    }
}
