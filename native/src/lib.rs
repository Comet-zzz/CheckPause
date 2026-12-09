mod book;
mod pgn;
mod pgn_import;
mod polyglot_table;
mod position;
mod practice;
mod puzzle_library;
mod puzzle_store;
mod review;

use std::fs::{self, File};
use std::io::{BufWriter, Write};

use csv::{ReaderBuilder, StringRecord};
use pyo3::exceptions::{PyIOError, PyRuntimeError};
use pyo3::prelude::*;
use serde::Serialize;

pub(crate) type HeaderPairs = Vec<(String, String)>;
type Game = (usize, usize, HeaderPairs);
type ParsedGame = pgn::ParsedGame;

#[cfg(windows)]
pub(crate) const JSONL_NEWLINE: &[u8] = b"\r\n";
#[cfg(not(windows))]
pub(crate) const JSONL_NEWLINE: &[u8] = b"\n";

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

pub(crate) fn parse_rating(value: &str) -> Option<i64> {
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
        if count.is_multiple_of(200) {
            progress.call1(py, (count,))?;
        }
    }
    output
        .flush()
        .map_err(|error| PyIOError::new_err(error.to_string()))?;
    Ok(Some(count))
}

pub(crate) fn is_py_space(character: char) -> bool {
    character.is_whitespace() || matches!(character, '\u{1c}'..='\u{1f}')
}

pub(crate) fn parse_header(line: &str) -> Option<(String, String)> {
    if !line.starts_with('[') {
        return None;
    }
    let mut characters = line.char_indices().skip(1);
    let (index, first) = characters.next()?;
    if !first.is_ascii_alphanumeric() {
        return None;
    }
    let mut key_end = index + first.len_utf8();
    for (index, character) in characters {
        if character.is_ascii_alphanumeric()
            || matches!(character, '_' | '+' | '#' | '=' | ':' | '-')
        {
            key_end = index + character.len_utf8();
        } else {
            break;
        }
    }
    let key = &line[1..key_end];
    let rest = &line[key_end..];
    let mut saw_space = false;
    let mut value_start = None;
    for (index, character) in rest.char_indices() {
        if is_py_space(character) {
            saw_space = true;
            continue;
        }
        if saw_space && character == '"' {
            value_start = Some(key_end + index + character.len_utf8());
        }
        break;
    }
    let value_start = value_start?;
    let closing = line.rfind('"')?;
    if closing < value_start {
        return None;
    }
    let after = &line[closing + 1..];
    if !after.starts_with(']') || !after[1..].chars().all(is_py_space) {
        return None;
    }
    let value = &line[value_start..closing];
    if value.contains('\r') {
        return None;
    }
    Some((key.to_owned(), value.to_owned()))
}

fn update_movetext_state(line: &str, in_comment: &mut bool) {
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
            '}' => *in_comment = false,
            ';' => semicolon_comment = true,
            _ => {}
        }
    }
}

pub(crate) fn scan_headers(text: &str) -> Option<(Vec<Game>, usize)> {
    let total = text.chars().count();
    let mut games = Vec::new();
    let mut headers: HeaderPairs = Vec::new();
    let mut game_start = 0usize;
    let mut char_offset = 0usize;
    let mut header_block = true;
    let mut empty_lines = 0usize;
    let mut in_comment = false;

    for line in text.split_inclusive('\n') {
        let content = line.trim_end_matches(&['\r', '\n'][..]);
        let line_len = line.chars().count();
        let parse_content = if char_offset == game_start {
            content.trim_start_matches('\u{feff}')
        } else {
            content
        };
        let at_top_level = !in_comment;

        if at_top_level {
            if parse_content.starts_with('%') || (header_block && parse_content.starts_with(';')) {
                char_offset += line_len;
                continue;
            }
            if header_block {
                if parse_content.trim().is_empty() {
                    if !headers.is_empty() && empty_lines >= 1 {
                        let end = char_offset + line_len;
                        games.push((game_start, end, std::mem::take(&mut headers)));
                        game_start = end;
                        empty_lines = 0;
                        char_offset = end;
                        continue;
                    }
                    empty_lines += 1;
                    char_offset += line_len;
                    continue;
                }
                if let Some((key, value)) = parse_header(parse_content) {
                    headers.push((key, value));
                    empty_lines = 0;
                    char_offset += line_len;
                    continue;
                }
                if parse_content.starts_with('[') {
                    empty_lines = 0;
                    char_offset += line_len;
                    continue;
                }
                header_block = false;
                empty_lines = 0;
            } else if parse_content.trim().is_empty() {
                let end = char_offset + line_len;
                if headers.is_empty() {
                    return Some((games, game_start));
                }
                games.push((game_start, end, std::mem::take(&mut headers)));
                game_start = end;
                header_block = true;
                char_offset = end;
                continue;
            }
        }

        update_movetext_state(content, &mut in_comment);
        char_offset += line_len;
    }

    if headers.is_empty() {
        return Some((games, game_start));
    }
    games.push((game_start, total, headers));
    Some((games, total))
}

#[pyfunction]
fn scan_pgn_games(py: Python<'_>, text: &str) -> Option<(Vec<Game>, usize)> {
    let text = text.to_owned();
    py.detach(|| scan_headers(&text))
}

#[pyfunction]
fn parse_pgn_game(py: Python<'_>, text: &str) -> Option<ParsedGame> {
    let text = text.to_owned();
    py.detach(|| pgn::parse_pgn(&text))
}

#[pymodule]
fn _checkpause_native(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(import_csv, module)?)?;
    module.add_function(wrap_pyfunction!(scan_pgn_games, module)?)?;
    module.add_function(wrap_pyfunction!(parse_pgn_game, module)?)?;
    module.add_function(wrap_pyfunction!(pgn_import::import_pgn, module)?)?;
    module.add_function(wrap_pyfunction!(pgn_import::load_openings, module)?)?;
    module.add_function(wrap_pyfunction!(pgn_import::validate_fen, module)?)?;
    module.add_function(wrap_pyfunction!(review::win_percent, module)?)?;
    module.add_function(wrap_pyfunction!(review::classify_move, module)?)?;
    module.add_function(wrap_pyfunction!(practice::record_attempt, module)?)?;
    module.add_function(wrap_pyfunction!(practice::load_attempts, module)?)?;
    module.add_function(wrap_pyfunction!(practice::clear_attempts, module)?)?;
    module.add_function(wrap_pyfunction!(practice::mistake_puzzles, module)?)?;
    module.add_function(wrap_pyfunction!(practice::attempt_summary, module)?)?;
    module.add_function(wrap_pyfunction!(practice::load_outbox, module)?)?;
    module.add_function(wrap_pyfunction!(practice::append_outbox, module)?)?;
    module.add_function(wrap_pyfunction!(practice::remove_outbox, module)?)?;
    module.add_function(wrap_pyfunction!(practice::clear_outbox, module)?)?;
    module.add_function(wrap_pyfunction!(
        practice::attach_outbox_account_id,
        module
    )?)?;
    module.add_function(wrap_pyfunction!(puzzle_library::load_index, module)?)?;
    module.add_function(wrap_pyfunction!(puzzle_library::save_index, module)?)?;
    module.add_function(wrap_pyfunction!(puzzle_library::add_index_entry, module)?)?;
    module.add_function(wrap_pyfunction!(
        puzzle_library::remove_index_entry,
        module
    )?)?;
    module.add_function(wrap_pyfunction!(puzzle_library::load_progress, module)?)?;
    module.add_function(wrap_pyfunction!(puzzle_library::save_progress, module)?)?;
    module.add_function(wrap_pyfunction!(puzzle_library::solved_indices, module)?)?;
    module.add_function(wrap_pyfunction!(puzzle_library::mark_solved, module)?)?;
    module.add_function(wrap_pyfunction!(puzzle_library::clear_progress, module)?)?;
    module.add_function(wrap_pyfunction!(puzzle_library::solved_keys, module)?)?;
    module.add_function(wrap_pyfunction!(puzzle_library::mark_solved_key, module)?)?;
    module.add_class::<book::OpeningBook>()?;
    module.add_class::<position::Position>()?;
    module.add_class::<puzzle_store::PuzzleReader>()?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{parse_header, scan_headers, HeaderPairs};

    fn tag<'a>(headers: &'a HeaderPairs, key: &str) -> Option<&'a str> {
        headers
            .iter()
            .rev()
            .find(|(name, _)| name == key)
            .map(|(_, value)| value.as_str())
    }

    #[test]
    fn keeps_header_values_verbatim() {
        assert_eq!(
            parse_header(r#"[Event "A \"quoted\" event"]"#),
            Some(("Event".to_owned(), r#"A \"quoted\" event"#.to_owned()))
        );
        assert_eq!(
            parse_header(r#"[Event "a\nb"]"#),
            Some(("Event".to_owned(), r#"a\nb"#.to_owned()))
        );
    }

    #[test]
    fn matches_python_chess_tag_syntax() {
        assert!(parse_header(r#"[ Event "a"]"#).is_none());
        assert!(parse_header(r#"[Event "a" ]"#).is_none());
        assert!(parse_header(r#"[Event"a"]"#).is_none());
        assert!(parse_header(r#"[Event "a"] extra"#).is_none());
        assert!(parse_header("[Event \"a\"]  ").is_some());
        assert!(parse_header(r#"[A+B "x"]"#).is_some());
        assert!(parse_header(r#"[Event "a]b"]"#).is_some());
    }

    #[test]
    fn does_not_treat_indented_tags_as_headers() {
        let text = "[Event \"E\"]\n [White \"W\"]\n\n1. e4 *\n";
        let (games, _stop) = scan_headers(text).unwrap();
        assert_eq!(games.len(), 1);
        assert_eq!(tag(&games[0].2, "Event"), Some("E"));
        assert_eq!(tag(&games[0].2, "White"), None);
    }

    #[test]
    fn strips_a_bom_from_the_first_line() {
        let text = "\u{feff}[Event \"E\"]\n\n1. e4 *\n";
        let (games, stop) = scan_headers(text).unwrap();
        assert_eq!(games.len(), 1);
        assert_eq!(tag(&games[0].2, "Event"), Some("E"));
        assert_eq!(stop, text.chars().count());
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
        let (games, _stop) = scan_headers(text).unwrap();
        assert_eq!(games.len(), 2);
        assert_eq!(tag(&games[0].2, "Event"), Some("First"));
        assert_eq!(tag(&games[1].2, "Event"), Some("Second"));
    }

    #[test]
    fn offsets_count_characters_not_utf8_bytes() {
        let text = "[Event \"中文\"]\n\n1. e4 *\n\n[Event \"下一盘\"]\n\n1. d4 *";
        let (games, _stop) = scan_headers(text).unwrap();
        let (start, end, _) = games[0];
        let chars: Vec<char> = text.chars().collect();
        let slice: String = chars[start..end].iter().collect();
        assert_eq!(slice, "[Event \"中文\"]\n\n1. e4 *\n\n");
    }

    #[test]
    fn stops_a_game_at_a_blank_line() {
        let text = "[Event \"One\"]\n\n1. e4 e5 *\n\nGenerated by Site\n";
        let (games, stop) = scan_headers(text).unwrap();
        assert_eq!(games.len(), 1);
        let (start, end, _) = games[0];
        assert_eq!(start, 0);
        assert_eq!(end, 27);
        assert_eq!(stop, 27);
        let chars: Vec<char> = text.chars().collect();
        let rest: String = chars[stop..].iter().collect();
        assert_eq!(rest, "Generated by Site\n");
    }

    #[test]
    fn skips_comment_lines_between_tags() {
        let text = "[Event \"X\"]\n; hello\n[White \"Y\"]\n\n1. e4 *\n";
        let (games, stop) = scan_headers(text).unwrap();
        assert_eq!(games.len(), 1);
        assert_eq!(stop, text.chars().count());
        let (_, _, headers) = &games[0];
        assert_eq!(tag(headers, "Event"), Some("X"));
        assert_eq!(tag(headers, "White"), Some("Y"));
    }

    #[test]
    fn keeps_a_second_tag_block_as_movetext_without_a_blank_separator() {
        let text = concat!(
            "[Event \"One\"]\n\n1. e4 e5 *\n",
            "[Event \"Two\"]\n[White \"B\"]\n\n",
            "1. d4 d5 *\n"
        );
        let (games, stop) = scan_headers(text).unwrap();
        assert_eq!(games.len(), 1);
        assert_eq!(games[0].1, 53);
        assert_eq!(stop, 53);
        let chars: Vec<char> = text.chars().collect();
        let slice: String = chars[games[0].0..games[0].1].iter().collect();
        assert!(slice.contains("[Event \"Two\"]"));
        assert!(!slice.contains("1. d4 d5"));
    }

    #[test]
    fn ends_a_tag_block_at_the_second_blank_line() {
        let text = "[Event \"X\"]\n\n\n1. e4 *\n";
        let (games, stop) = scan_headers(text).unwrap();
        assert_eq!(games.len(), 1);
        assert_eq!(games[0].1, 14);
        assert_eq!(stop, 14);
    }

    #[test]
    fn leaves_headerless_games_to_python() {
        assert_eq!(scan_headers("1. e4 e5 *"), Some((Vec::new(), 0)));
        assert_eq!(
            scan_headers("[Event \"broken\n\n1. e4 *"),
            Some((Vec::new(), 0))
        );
    }
}
