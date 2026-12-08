use std::collections::HashMap;
use std::fs::{self, File};
use std::io::{BufWriter, Write};

use cozy_chess::Square;
use pyo3::exceptions::{PyIOError, PyRuntimeError};
use pyo3::prelude::*;
use serde::Serialize;

use crate::pgn::{self, Ply};
use crate::{parse_rating, scan_headers};

#[derive(Serialize)]
struct Puzzle {
    id: String,
    fen: String,
    moves: Vec<String>,
    rating: Option<i64>,
    themes: Vec<String>,
    opponent_first: bool,
}

fn header_value<'a>(headers: &'a [(String, String)], key: &str) -> Option<&'a str> {
    headers
        .iter()
        .rev()
        .find(|(name, _)| name == key)
        .map(|(_, value)| value.as_str())
}

fn square_name(index: usize) -> Option<String> {
    Square::try_index(index).map(|square| square.to_string())
}

fn ply_uci(ply: &Ply) -> Option<String> {
    let from = square_name(ply.1)?;
    let to = square_name(ply.2)?;
    let mut uci = format!("{from}{to}");
    if let Some(promotion) = ply.3 {
        uci.push(match promotion {
            2 => 'n',
            3 => 'b',
            4 => 'r',
            5 => 'q',
            _ => return None,
        });
    }
    Some(uci)
}

fn mainline_moves(plies: &[Ply]) -> Vec<String> {
    let mut first_child: HashMap<Option<usize>, usize> = HashMap::new();
    for (index, ply) in plies.iter().enumerate() {
        first_child.entry(ply.0).or_insert(index);
    }
    let mut moves = Vec::new();
    let mut parent = None;
    while let Some(&index) = first_child.get(&parent) {
        let Some(uci) = ply_uci(&plies[index]) else {
            break;
        };
        moves.push(uci);
        parent = Some(index);
    }
    moves
}

#[pyfunction]
pub fn import_pgn(
    py: Python<'_>,
    source: &str,
    target: &str,
    progress: Py<PyAny>,
    should_stop: Py<PyAny>,
) -> PyResult<Option<usize>> {
    let text = match fs::read_to_string(source) {
        Ok(text) => text,
        Err(error) if error.kind() == std::io::ErrorKind::InvalidData => return Ok(None),
        Err(error) => return Err(PyIOError::new_err(error.to_string())),
    };
    let Some((games, stop)) = scan_headers(&text) else {
        return Ok(None);
    };
    let characters: Vec<char> = text.chars().collect();
    if stop != characters.len() {
        return Ok(None);
    }

    let mut output = BufWriter::new(
        File::create(target).map_err(|error| PyIOError::new_err(error.to_string()))?,
    );
    let mut count = 0usize;
    for (start, end, _) in games {
        let slice: String = characters[start..end].iter().collect();
        let Some((headers, _, plies, _)) = pgn::parse_pgn(&slice) else {
            drop(output);
            let _ = fs::remove_file(target);
            return Ok(None);
        };
        let fen = header_value(&headers, "FEN").unwrap_or("").trim();
        if fen.is_empty() {
            continue;
        }
        let moves = mainline_moves(&plies);
        if moves.is_empty() {
            continue;
        }
        if should_stop.call0(py)?.extract::<bool>(py)? {
            drop(output);
            let _ = fs::remove_file(target);
            return Err(PyRuntimeError::new_err("cancelled"));
        }
        let puzzle = Puzzle {
            id: header_value(&headers, "Event")
                .unwrap_or("")
                .trim()
                .to_owned(),
            fen: fen.to_owned(),
            moves,
            rating: header_value(&headers, "Rating").and_then(parse_rating),
            themes: header_value(&headers, "Themes")
                .unwrap_or("")
                .split_whitespace()
                .map(str::to_owned)
                .collect(),
            opponent_first: false,
        };
        serde_json::to_writer(&mut output, &puzzle)
            .map_err(|error| PyRuntimeError::new_err(error.to_string()))?;
        output
            .write_all(crate::JSONL_NEWLINE)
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

#[pyfunction]
pub fn load_openings(path: &str) -> Option<Vec<(String, Vec<String>)>> {
    let text = fs::read_to_string(path).ok()?;
    let (games, stop) = scan_headers(&text)?;
    let characters: Vec<char> = text.chars().collect();
    if stop != characters.len() {
        return None;
    }
    let mut openings = Vec::new();
    for (start, end, _) in games {
        let slice: String = characters[start..end].iter().collect();
        let (headers, _, plies, _) = pgn::parse_pgn(&slice)?;
        let moves = mainline_moves(&plies);
        if moves.is_empty() {
            continue;
        }
        let name = header_value(&headers, "Opening")
            .map(str::trim)
            .filter(|name| !name.is_empty())
            .map(str::to_owned)
            .unwrap_or_else(|| format!("Opening {}", openings.len() + 1));
        openings.push((name, moves));
    }
    Some(openings)
}
#[pyfunction]
pub fn validate_fen(fen: &str) -> Vec<String> {
    let placement = fen.split_whitespace().next().unwrap_or("");
    let rows: Vec<&str> = placement.split('/').collect();
    let mut issues = Vec::new();
    if rows.len() != 8 {
        issues.push("kings".to_owned());
        return issues;
    }
    let mut kings = [0i32; 2];
    let mut pawns = [0i32; 2];
    let mut pawns_on_back_rank = false;
    for (row_index, row) in rows.iter().enumerate() {
        let rank_index = 7 - row_index;
        for symbol in row.chars() {
            let color = if symbol.is_ascii_uppercase() { 0 } else { 1 };
            match symbol.to_ascii_lowercase() {
                'k' => kings[color] += 1,
                'p' => {
                    pawns[color] += 1;
                    if rank_index == 0 || rank_index == 7 {
                        pawns_on_back_rank = true;
                    }
                }
                'q' | 'r' | 'b' | 'n' => {}
                digit if digit.is_ascii_digit() => {}
                _ => {}
            }
        }
    }
    if kings[0] != 1 {
        issues.push("kings".to_owned());
    }
    if kings[1] != 1 {
        issues.push("kings".to_owned());
    }
    if pawns[0] > 8 || pawns[1] > 8 {
        issues.push("pawns".to_owned());
    } else if pawns_on_back_rank {
        issues.push("pawns".to_owned());
    }
    issues
}
#[cfg(test)]
mod tests {
    use super::{mainline_moves, ply_uci};
    use crate::pgn::parse_pgn;

    fn moves(text: &str) -> Vec<String> {
        let (_, _, plies, _) = parse_pgn(text).expect("game should parse");
        mainline_moves(&plies)
    }

    #[test]
    fn takes_the_mainline_and_skips_variations() {
        assert_eq!(
            moves("1. e4 e5 (1... c5 2. Nf3) 2. Nf3 Nc6 *"),
            vec!["e2e4", "e7e5", "g1f3", "b8c6"]
        );
    }

    #[test]
    fn keeps_promotion_moves() {
        assert_eq!(
            moves("[FEN \"8/P7/8/8/8/8/8/4K2k w - - 0 1\"]\n\n1. a8=Q *"),
            vec!["a7a8q"]
        );
    }

    #[test]
    fn formats_castling_as_king_moves() {
        let (_, _, plies, _) =
            parse_pgn("[FEN \"r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1\"]\n\n1. O-O O-O-O").unwrap();
        assert_eq!(ply_uci(&plies[0]).as_deref(), Some("e1g1"));
        assert_eq!(ply_uci(&plies[1]).as_deref(), Some("e8c8"));
    }
}
