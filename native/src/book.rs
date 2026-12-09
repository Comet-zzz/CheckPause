use std::fs;

use cozy_chess::{Board, Color, File, Piece, Rank, Square};
use pyo3::exceptions::{PyIOError, PyValueError};
use pyo3::prelude::*;

use crate::polyglot_table::POLYGLOT_RANDOM_ARRAY;
use crate::position::parse_fen;

const ENTRY_SIZE: usize = 16;
const PIECES: [Piece; 6] = [
    Piece::Pawn,
    Piece::Knight,
    Piece::Bishop,
    Piece::Rook,
    Piece::Queen,
    Piece::King,
];

#[derive(Clone, Copy)]
struct Entry {
    key: u64,
    raw_move: u16,
    weight: u16,
}

fn piece_index(piece: Piece) -> usize {
    match piece {
        Piece::Pawn => 0,
        Piece::Knight => 1,
        Piece::Bishop => 2,
        Piece::Rook => 3,
        Piece::Queen => 4,
        Piece::King => 5,
    }
}

fn polyglot_hash(board: &Board) -> u64 {
    let mut hash = 0u64;

    // PolyGlot encodes black pieces first: colour index 0 = black, 1 = white.
    for (pivot, color) in [(1usize, Color::White), (0, Color::Black)] {
        for piece in PIECES {
            let base = 64 * (piece_index(piece) * 2 + pivot);
            for square in board.colored_pieces(color, piece) {
                hash ^= POLYGLOT_RANDOM_ARRAY[base + square as usize];
            }
        }
    }

    for (base, color) in [(768usize, Color::White), (770, Color::Black)] {
        let rights = board.castle_rights(color);
        if rights.short.is_some() {
            hash ^= POLYGLOT_RANDOM_ARRAY[base];
        }
        if rights.long.is_some() {
            hash ^= POLYGLOT_RANDOM_ARRAY[base + 1];
        }
    }

    if let Some(ep_file) = board.en_passant() {
        let turn = board.side_to_move();
        let ep_rank = Rank::Sixth.relative_to(turn) as usize;
        let capture_rank = if turn == Color::White {
            ep_rank.checked_sub(1)
        } else {
            ep_rank.checked_add(1)
        };
        if let Some(capture_rank) = capture_rank.and_then(Rank::try_index) {
            let mut adjacent = false;
            for delta in [-1i8, 1] {
                let index = ep_file as i8 + delta;
                if !(0..8).contains(&index) {
                    continue;
                }
                let Some(file) = File::try_index(index as usize) else {
                    continue;
                };
                let square = Square::new(file, capture_rank);
                if board.piece_on(square) == Some(Piece::Pawn)
                    && board.color_on(square) == Some(turn)
                {
                    adjacent = true;
                    break;
                }
            }
            if adjacent {
                hash ^= POLYGLOT_RANDOM_ARRAY[772 + ep_file as usize];
            }
        }
    }

    if board.side_to_move() == Color::White {
        hash ^= POLYGLOT_RANDOM_ARRAY[780];
    }

    hash
}

fn decode_uci(raw: u16) -> Option<String> {
    let to = Square::try_index((raw & 0x3f) as usize)?;
    let from = Square::try_index(((raw >> 6) & 0x3f) as usize)?;
    let mut text = format!("{from}{to}");
    let promotion = match (raw >> 12) & 0x7 {
        0 => return Some(text),
        1 => 'n',
        2 => 'b',
        3 => 'r',
        4 => 'q',
        _ => return None,
    };
    text.push(promotion);
    Some(text)
}

fn lower_bound(entries: &[Entry], key: u64) -> usize {
    let mut low = 0usize;
    let mut high = entries.len();
    while low < high {
        let mid = (low + high) / 2;
        if entries[mid].key < key {
            low = mid + 1;
        } else {
            high = mid;
        }
    }
    low
}

/// A PolyGlot opening book, looked up by position hash.
///
/// The bundled `assets/opening_book.bin` was built from standard-chess opening
/// lines, so the lookup only applies to standard chess (not Chess960).
#[pyclass(module = "_checkpause_native")]
pub struct OpeningBook {
    entries: Vec<Entry>,
}

#[pymethods]
impl OpeningBook {
    #[new]
    fn new(path: &str) -> PyResult<Self> {
        let bytes = fs::read(path).map_err(|error| PyIOError::new_err(error.to_string()))?;
        if bytes.len() % ENTRY_SIZE != 0 {
            return Err(PyValueError::new_err(
                "invalid opening book: file size is not a multiple of 16 bytes",
            ));
        }
        let mut entries = Vec::with_capacity(bytes.len() / ENTRY_SIZE);
        for chunk in bytes.chunks_exact(ENTRY_SIZE) {
            entries.push(Entry {
                key: u64::from_be_bytes(chunk[0..8].try_into().unwrap()),
                raw_move: u16::from_be_bytes(chunk[8..10].try_into().unwrap()),
                weight: u16::from_be_bytes(chunk[10..12].try_into().unwrap()),
            });
        }
        entries.sort_by_key(|entry| entry.key);
        Ok(Self { entries })
    }

    fn __len__(&self) -> usize {
        self.entries.len()
    }

    fn is_book_move(
        &self,
        fen: &str,
        uci: &str,
        min_weight: u16,
        chess960: bool,
    ) -> PyResult<bool> {
        if chess960 {
            return Ok(false);
        }
        let (board, _, _) = parse_fen(Some(fen)).map_err(PyValueError::new_err)?;
        let key = polyglot_hash(&board);
        let needle = uci.trim().to_ascii_lowercase();
        let start = lower_bound(&self.entries, key);
        for entry in &self.entries[start..] {
            if entry.key != key {
                break;
            }
            if entry.weight < min_weight {
                continue;
            }
            if decode_uci(entry.raw_move).as_deref() == Some(needle.as_str()) {
                return Ok(true);
            }
        }
        Ok(false)
    }
}

#[cfg(test)]
mod tests {
    use super::{decode_uci, polyglot_hash};
    use crate::position::parse_fen;

    const STARTING_FEN: &str = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

    #[test]
    fn startpos_hash_matches_polyglot() {
        let (board, _, _) = parse_fen(Some(STARTING_FEN)).unwrap();
        assert_eq!(polyglot_hash(&board), 0x463b_9618_1691_fc9c);
    }

    #[test]
    fn decodes_plain_and_promotion_moves() {
        // e2e4: to=e4(28), from=e2(12)
        assert_eq!(decode_uci(28 | (12 << 6)).as_deref(), Some("e2e4"));
        // a7a8q: to=a8(56), from=a7(48), promotion=queen(4)
        assert_eq!(
            decode_uci(56 | (48 << 6) | (4 << 12)).as_deref(),
            Some("a7a8q")
        );
    }
}
