use std::sync::OnceLock;

use cozy_chess::{Board, CastleRights, Color, File, Move, Piece, Rank, Square};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

const PY_PAWN: u8 = 1;
const PY_KNIGHT: u8 = 2;
const PY_BISHOP: u8 = 3;
const PY_ROOK: u8 = 4;
const PY_QUEEN: u8 = 5;
const PY_KING: u8 = 6;

const DEFAULT_FEN: &str = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

fn py_piece(piece: Piece) -> u8 {
    match piece {
        Piece::Pawn => PY_PAWN,
        Piece::Knight => PY_KNIGHT,
        Piece::Bishop => PY_BISHOP,
        Piece::Rook => PY_ROOK,
        Piece::Queen => PY_QUEEN,
        Piece::King => PY_KING,
    }
}

fn promotion_char(piece: Piece) -> Option<char> {
    match piece {
        Piece::Knight => Some('n'),
        Piece::Bishop => Some('b'),
        Piece::Rook => Some('r'),
        Piece::Queen => Some('q'),
        _ => None,
    }
}

fn parse_promotion(byte: u8) -> Option<Piece> {
    match byte {
        b'n' | b'N' => Some(Piece::Knight),
        b'b' | b'B' => Some(Piece::Bishop),
        b'r' | b'R' => Some(Piece::Rook),
        b'q' | b'Q' => Some(Piece::Queen),
        _ => None,
    }
}

fn piece_letter(piece: Piece) -> char {
    match piece {
        Piece::Knight => 'N',
        Piece::Bishop => 'B',
        Piece::Rook => 'R',
        Piece::Queen => 'Q',
        Piece::King => 'K',
        Piece::Pawn => 'P',
    }
}

pub(crate) fn all_legal_moves(board: &Board) -> Vec<Move> {
    let mut moves = Vec::with_capacity(64);
    board.generate_moves(|piece_moves| {
        moves.extend(piece_moves);
        false
    });
    moves
}

fn has_legal_moves(board: &Board) -> bool {
    board.generate_moves(|_| true)
}

fn is_castle(board: &Board, mv: Move) -> bool {
    board.piece_on(mv.from) == Some(Piece::King)
        && board.piece_on(mv.to) == Some(Piece::Rook)
        && board.color_on(mv.to) == board.color_on(mv.from)
}

fn display_move(board: &Board, mv: Move, chess960: bool) -> Move {
    if chess960 || !is_castle(board, mv) {
        return mv;
    }
    let file = if mv.to.file() > mv.from.file() {
        File::G
    } else {
        File::C
    };
    Move {
        from: mv.from,
        to: Square::new(file, mv.from.rank()),
        promotion: None,
    }
}

fn format_uci(mv: Move) -> String {
    let mut text = format!("{}{}", mv.from, mv.to);
    if let Some(promotion) = mv.promotion.and_then(promotion_char) {
        text.push(promotion);
    }
    text
}

const CHESS960_COUNT: u16 = 960;

fn chess960_back_rank(index: u16) -> [Piece; 8] {
    let mut number = index;
    let light_bishop = number % 4;
    number /= 4;
    let dark_bishop = number % 4;
    number /= 4;
    let queen = number % 6;
    number /= 6;

    let mut first = 0i32;
    let mut second = 0i32;
    for candidate in 0..4i32 {
        let candidate_second = number as i32 + (3 - candidate) * (4 - candidate) / 2 - 5;
        if candidate < candidate_second && (1..=4).contains(&candidate_second) {
            first = candidate;
            second = candidate_second;
            break;
        }
    }

    let light_file = (light_bishop * 2 + 1) as usize;
    let dark_file = (dark_bishop * 2) as usize;
    let mut queen_file = queen as usize;
    if light_file.min(dark_file) <= queen_file {
        queen_file += 1;
    }
    if light_file.max(dark_file) <= queen_file {
        queen_file += 1;
    }

    let mut rank: [Option<Piece>; 8] = [None; 8];
    let mut used = [false; 8];
    for (file, piece) in [
        (light_file, Piece::Bishop),
        (dark_file, Piece::Bishop),
        (queen_file, Piece::Queen),
    ] {
        rank[file] = Some(piece);
        used[file] = true;
    }

    for file in 0..8 {
        if !used[file] {
            if first == 0 || second == 0 {
                rank[file] = Some(Piece::Knight);
                used[file] = true;
            }
            first -= 1;
            second -= 1;
        }
    }

    for file in 0..8 {
        if !used[file] {
            rank[file] = Some(Piece::Rook);
            used[file] = true;
            break;
        }
    }
    for file in 1..8 {
        if !used[file] {
            rank[file] = Some(Piece::King);
            used[file] = true;
            break;
        }
    }
    for file in 2..8 {
        if !used[file] {
            rank[file] = Some(Piece::Rook);
            break;
        }
    }

    std::array::from_fn(|file| rank[file].expect("chess960 slot"))
}

fn chess960_placement(index: u16) -> String {
    let rank = chess960_back_rank(index);
    let black: String = rank
        .iter()
        .map(|piece| piece_letter(*piece).to_ascii_lowercase())
        .collect();
    let white: String = rank.iter().map(|piece| piece_letter(*piece)).collect();
    format!("{black}/pppppppp/8/8/8/8/PPPPPPPP/{white}")
}

#[pyfunction]
pub fn chess960_start_fen(index: u16) -> PyResult<String> {
    if index >= CHESS960_COUNT {
        return Err(PyValueError::new_err(format!(
            "chess960 position index not 0 <= {index} <= 959"
        )));
    }
    let placement = chess960_placement(index);
    let raw = format!("{placement} w KQkq - 0 1");
    let (board, halfmove, fullmove) = parse_fen(Some(&raw)).map_err(PyValueError::new_err)?;
    Ok(full_fen(&board, halfmove, fullmove))
}

fn chess960_placements() -> &'static [String] {
    static PLACEMENTS: OnceLock<Vec<String>> = OnceLock::new();
    PLACEMENTS.get_or_init(|| (0..CHESS960_COUNT).map(chess960_placement).collect())
}

#[pyfunction]
pub fn chess960_index_for_fen(fen: &str) -> Option<u16> {
    let parts: Vec<&str> = fen.split(' ').collect();
    if parts.len() != 6 || !parts[0].contains('/') {
        return None;
    }
    chess960_placements()
        .iter()
        .position(|placement| placement == parts[0])
        .map(|index| index as u16)
}

fn castling_drag_move(board: &Board, from: Square, to: Square) -> Option<Move> {
    for mv in all_legal_moves(board) {
        if mv.from != from || !is_castle(board, mv) {
            continue;
        }
        let file = if mv.to.file() > mv.from.file() {
            File::G
        } else {
            File::C
        };
        if Square::new(file, mv.from.rank()) == to {
            return Some(mv);
        }
    }
    None
}

pub(crate) fn parse_uci(board: &Board, uci: &str, chess960: bool) -> Option<(Move, String)> {
    let text = uci.trim();
    if text.len() != 4 && text.len() != 5 {
        return None;
    }
    let from: Square = text.get(0..2)?.parse().ok()?;
    let to: Square = text.get(2..4)?.parse().ok()?;
    let promotion = if text.len() == 5 {
        Some(parse_promotion(text.as_bytes()[4])?)
    } else {
        None
    };
    for candidate in all_legal_moves(board) {
        let shown = display_move(board, candidate, chess960);
        if shown.from == from && shown.to == to && shown.promotion == promotion {
            return Some((candidate, format_uci(shown)));
        }
        if chess960
            && candidate.from == from
            && candidate.to == to
            && candidate.promotion == promotion
        {
            return Some((
                candidate,
                format_uci(display_move(board, candidate, chess960)),
            ));
        }
    }
    None
}

fn has_insufficient_material(board: &Board, color: Color) -> bool {
    let pieces = |piece: Piece| board.colored_pieces(color, piece);
    if (pieces(Piece::Pawn) | pieces(Piece::Rook) | pieces(Piece::Queen)).len() > 0 {
        return false;
    }
    if pieces(Piece::Knight).len() > 0 {
        let opponent_extra =
            board.colors(!color) & !board.pieces(Piece::King) & !board.pieces(Piece::Queen);
        return board.colors(color).len() <= 2 && opponent_extra.len() == 0;
    }
    if pieces(Piece::Bishop).len() > 0 {
        let mut dark = false;
        let mut light = false;
        for square in board.pieces(Piece::Bishop) {
            if (square.file() as usize + square.rank() as usize) % 2 == 0 {
                dark = true;
            } else {
                light = true;
            }
        }
        let same_color = !(dark && light);
        return same_color
            && board.pieces(Piece::Pawn).len() == 0
            && board.pieces(Piece::Knight).len() == 0;
    }
    true
}

fn insufficient_material(board: &Board) -> bool {
    has_insufficient_material(board, Color::White) && has_insufficient_material(board, Color::Black)
}

fn xfen_castling(board: &Board) -> String {
    let mut text = String::new();
    for color in [Color::White, Color::Black] {
        let rights: &CastleRights = board.castle_rights(color);
        let king_file = board.king(color).file();
        let back_rank = Rank::First.relative_to(color);
        let mut rooks = Vec::new();
        for file in File::ALL {
            if board
                .colored_pieces(color, Piece::Rook)
                .has(Square::new(file, back_rank))
            {
                rooks.push(file);
            }
        }
        for file in [rights.short, rights.long].into_iter().flatten() {
            let a_side = file < king_file;
            let ambiguous = rooks
                .iter()
                .any(|other| *other != file && (*other < king_file) == a_side);
            let mut letter = if ambiguous {
                char::from(file)
            } else if a_side {
                'q'
            } else {
                'k'
            };
            if color == Color::White {
                letter = letter.to_ascii_uppercase();
            }
            text.push(letter);
        }
    }
    if text.is_empty() {
        "-".to_owned()
    } else {
        text
    }
}

fn xfen_en_passant(board: &Board) -> String {
    let Some(file) = board.en_passant() else {
        return "-".to_owned();
    };
    let square = Square::new(file, Rank::Sixth.relative_to(board.side_to_move()));
    let mut legal = false;
    board.generate_moves(|moves| {
        for mv in moves {
            if mv.to == square && board.piece_on(mv.from) == Some(Piece::Pawn) {
                legal = true;
                return true;
            }
        }
        false
    });
    if legal {
        format!("{}", square)
    } else {
        "-".to_owned()
    }
}

fn board_fen(board: &Board) -> String {
    format!("{}", board)
        .split(' ')
        .next()
        .unwrap_or_default()
        .to_owned()
}

fn full_fen(board: &Board, halfmove: u32, fullmove: u32) -> String {
    let turn = if board.side_to_move() == Color::White {
        "w"
    } else {
        "b"
    };
    format!(
        "{} {} {} {} {} {}",
        board_fen(board),
        turn,
        xfen_castling(board),
        xfen_en_passant(board),
        halfmove.max(0),
        fullmove.max(1)
    )
}

fn translate_castling(board: &Board, castling: &str) -> Option<String> {
    let mut text = String::new();
    for flag in castling.chars() {
        if flag == '-' {
            continue;
        }
        let color = if flag.is_ascii_uppercase() {
            Color::White
        } else {
            Color::Black
        };
        let back_rank = Rank::First.relative_to(color);
        let king_file = board.king(color).file();
        let lower = flag.to_ascii_lowercase();
        let file = match lower {
            'k' => {
                let mut chosen = None;
                for file in File::ALL {
                    if board
                        .colored_pieces(color, Piece::Rook)
                        .has(Square::new(file, back_rank))
                    {
                        chosen = Some(file);
                    }
                }
                match chosen {
                    Some(file) if king_file < file => file,
                    _ => File::H,
                }
            }
            'q' => {
                let mut chosen = None;
                for file in File::ALL {
                    if board
                        .colored_pieces(color, Piece::Rook)
                        .has(Square::new(file, back_rank))
                    {
                        chosen = Some(file);
                        break;
                    }
                }
                match chosen {
                    Some(file) if file < king_file => file,
                    _ => File::A,
                }
            }
            'a'..='h' => File::try_index((lower as u8 - b'a') as usize)?,
            _ => return None,
        };
        let mut letter = char::from(file);
        if color == Color::White {
            letter = letter.to_ascii_uppercase();
        }
        text.push(letter);
    }
    if text.is_empty() {
        Some("-".to_owned())
    } else {
        Some(text)
    }
}

pub(crate) fn parse_fen(fen: Option<&str>) -> Result<(Board, u32, u32), String> {
    let raw = fen.unwrap_or(DEFAULT_FEN).trim();
    let parts: Vec<&str> = raw.split_whitespace().collect();
    if parts.is_empty() {
        return Err("empty fen".to_owned());
    }
    if parts.len() > 6 {
        return Err("too many fields in fen".to_owned());
    }
    let board_part = parts[0];
    let turn = parts.get(1).copied().unwrap_or("w");
    let castling = parts.get(2).copied().unwrap_or("-");
    let en_passant = parts.get(3).copied().unwrap_or("-");
    let halfmove = match parts.get(4) {
        Some(value) => value
            .parse::<u32>()
            .map_err(|_| "invalid halfmove clock".to_owned())?,
        None => 0,
    };
    let fullmove = match parts.get(5) {
        Some(value) => value
            .parse::<u32>()
            .map_err(|_| "invalid fullmove number".to_owned())?,
        None => 1,
    };
    if fullmove == 0 {
        return Err("fullmove number must be at least 1".to_owned());
    }
    let base_fen = format!("{board_part} {turn} - {en_passant} 0 1");
    let base = Board::from_fen(&base_fen, false).map_err(|error| error.to_string())?;
    let rights =
        translate_castling(&base, castling).ok_or_else(|| "invalid castling rights".to_owned())?;
    let normalized = format!("{board_part} {turn} {rights} {en_passant} 0 1");
    let board = Board::from_fen(&normalized, true).map_err(|error| error.to_string())?;
    Ok((board, halfmove, fullmove))
}

fn perft_board(board: &Board, depth: u32) -> u64 {
    if depth == 0 {
        return 1;
    }
    let mut total = 0;
    board.generate_moves(|moves| {
        for mv in moves {
            let mut next = board.clone();
            next.play(mv);
            total += perft_board(&next, depth - 1);
        }
        false
    });
    total
}

fn repetition_count(board: &Board, history: &[Board]) -> usize {
    1 + history
        .iter()
        .filter(|previous| previous.same_position(board))
        .count()
}

fn san(board: &Board, mv: Move, chess960: bool) -> String {
    let moved = board.piece_on(mv.from).unwrap_or(Piece::Pawn);
    let mut text = String::new();
    if is_castle(board, mv) {
        text.push_str(if mv.to.file() > mv.from.file() {
            "O-O"
        } else {
            "O-O-O"
        });
    } else if moved == Piece::Pawn {
        if mv.from.file() != mv.to.file() {
            text.push(char::from(mv.from.file()));
            text.push('x');
        }
        text.push_str(&format!("{}", mv.to));
        if let Some(promotion) = mv.promotion {
            text.push('=');
            text.push(piece_letter(promotion));
        }
    } else {
        text.push(piece_letter(moved));
        let target = display_move(board, mv, chess960).to;
        let mut others = Vec::new();
        for candidate in all_legal_moves(board) {
            if candidate == mv {
                continue;
            }
            if board.piece_on(candidate.from) != Some(moved) {
                continue;
            }
            if display_move(board, candidate, chess960).to != target {
                continue;
            }
            others.push(candidate.from);
        }
        if !others.is_empty() {
            let same_file = others.iter().any(|square| square.file() == mv.from.file());
            let same_rank = others.iter().any(|square| square.rank() == mv.from.rank());
            if !same_file {
                text.push(char::from(mv.from.file()));
            } else if !same_rank {
                text.push(char::from(mv.from.rank()));
            } else {
                text.push_str(&format!("{}", mv.from));
            }
        }
        if board.piece_on(mv.to).is_some() {
            text.push('x');
        }
        text.push_str(&format!("{}", mv.to));
    }

    let mut probe = board.clone();
    probe.play(mv);
    if probe.checkers().len() > 0 {
        text.push(if has_legal_moves(&probe) { '+' } else { '#' });
    }
    text
}

/// A chess position backed by the Rust rules engine.
///
/// The API mirrors the subset of ``python-chess`` that CheckPause needs, so
/// callers can switch to it module by module without touching the GUI.
#[pyclass(module = "_checkpause_native")]
#[derive(Clone)]
pub struct Position {
    board: Board,
    chess960: bool,
    halfmove_clock: u32,
    fullmove_number: u32,
    history: Vec<Board>,
    counters: Vec<(u32, u32)>,
    played: Vec<String>,
}

#[pymethods]
impl Position {
    #[new]
    #[pyo3(signature = (fen=None, chess960=false))]
    fn new(fen: Option<&str>, chess960: bool) -> PyResult<Self> {
        let (board, halfmove_clock, fullmove_number) =
            parse_fen(fen).map_err(PyValueError::new_err)?;
        Ok(Self {
            board,
            chess960,
            halfmove_clock,
            fullmove_number,
            history: Vec::new(),
            counters: Vec::new(),
            played: Vec::new(),
        })
    }

    fn fen(&self) -> String {
        full_fen(&self.board, self.halfmove_clock, self.fullmove_number)
    }

    fn board_fen(&self) -> String {
        board_fen(&self.board)
    }

    #[getter]
    fn turn(&self) -> bool {
        self.board.side_to_move() == Color::White
    }

    #[getter]
    fn halfmove_clock(&self) -> u32 {
        self.halfmove_clock
    }

    #[setter]
    fn set_halfmove_clock(&mut self, value: u32) {
        self.halfmove_clock = value;
    }

    #[getter]
    fn fullmove_number(&self) -> u32 {
        self.fullmove_number
    }

    #[setter]
    fn set_fullmove_number(&mut self, value: u32) {
        self.fullmove_number = value.max(1);
    }

    #[getter]
    fn ep_square(&self) -> Option<u8> {
        self.board.en_passant().map(|file| {
            let square = Square::new(file, Rank::Sixth.relative_to(self.board.side_to_move()));
            square as u8
        })
    }

    fn legal_moves(&self) -> Vec<String> {
        all_legal_moves(&self.board)
            .into_iter()
            .map(|mv| format_uci(display_move(&self.board, mv, self.chess960)))
            .collect()
    }

    fn legal_moves_from(&self, square: u8) -> PyResult<Vec<String>> {
        let from = Square::try_index(square as usize)
            .ok_or_else(|| PyValueError::new_err("square out of range"))?;
        Ok(all_legal_moves(&self.board)
            .into_iter()
            .filter(|mv| mv.from == from)
            .map(|mv| format_uci(display_move(&self.board, mv, self.chess960)))
            .collect())
    }

    fn castling_move(&self, from: u8, to: u8) -> PyResult<Option<String>> {
        if !self.chess960 {
            return Ok(None);
        }
        let from = Square::try_index(from as usize)
            .ok_or_else(|| PyValueError::new_err("square out of range"))?;
        let to = Square::try_index(to as usize)
            .ok_or_else(|| PyValueError::new_err("square out of range"))?;
        Ok(castling_drag_move(&self.board, from, to).map(format_uci))
    }

    fn is_legal(&self, uci: &str) -> bool {
        parse_uci(&self.board, uci, self.chess960).is_some()
    }

    fn san(&self, uci: &str) -> PyResult<String> {
        let (mv, _) = parse_uci(&self.board, uci, self.chess960)
            .ok_or_else(|| PyValueError::new_err(format!("illegal move: {uci}")))?;
        Ok(san(&self.board, mv, self.chess960))
    }

    fn push_uci(&mut self, uci: &str) -> PyResult<String> {
        let (mv, shown) = parse_uci(&self.board, uci, self.chess960)
            .ok_or_else(|| PyValueError::new_err(format!("illegal move: {uci}")))?;
        let mover = self.board.side_to_move();
        let castle = is_castle(&self.board, mv);
        let is_capture = !castle
            && (self.board.piece_on(mv.to).is_some()
                || (self.board.piece_on(mv.from) == Some(Piece::Pawn)
                    && mv.from.file() != mv.to.file()));
        let is_pawn = self.board.piece_on(mv.from) == Some(Piece::Pawn);
        let halfmove = if is_capture || is_pawn {
            0
        } else {
            self.halfmove_clock.saturating_add(1)
        };
        let fullmove = if mover == Color::Black {
            self.fullmove_number.saturating_add(1)
        } else {
            self.fullmove_number
        };
        self.history.push(self.board.clone());
        self.counters
            .push((self.halfmove_clock, self.fullmove_number));
        self.played.push(shown.clone());
        self.board.play(mv);
        self.halfmove_clock = halfmove;
        self.fullmove_number = fullmove;
        Ok(shown)
    }

    fn pop(&mut self) -> Option<String> {
        let previous = self.history.pop()?;
        let (halfmove, fullmove) = self.counters.pop()?;
        self.board = previous;
        self.halfmove_clock = halfmove;
        self.fullmove_number = fullmove;
        self.played.pop()
    }

    fn attackers(&self, white: bool, square: u8) -> PyResult<Vec<u8>> {
        let color = if white { Color::White } else { Color::Black };
        let target = Square::try_index(square as usize)
            .ok_or_else(|| PyValueError::new_err("square out of range"))?;
        Ok(crate::review::attackers(&self.board, color, target)
            .into_iter()
            .map(|square| square as u8)
            .collect())
    }
    fn king(&self, white: bool) -> Option<u8> {
        let color = if white { Color::White } else { Color::Black };
        self.board
            .colored_pieces(color, Piece::King)
            .into_iter()
            .next()
            .map(|square| square as u8)
    }
    fn piece_at(&self, square: u8) -> Option<(bool, u8)> {
        let square = Square::try_index(square as usize)?;
        let piece = self.board.piece_on(square)?;
        Some((
            self.board.color_on(square) == Some(Color::White),
            py_piece(piece),
        ))
    }

    fn is_check(&self) -> bool {
        !self.board.checkers().is_empty()
    }

    fn is_checkmate(&self) -> bool {
        !self.board.checkers().is_empty() && !has_legal_moves(&self.board)
    }

    fn is_stalemate(&self) -> bool {
        self.board.checkers().is_empty() && !has_legal_moves(&self.board)
    }

    fn is_insufficient_material(&self) -> bool {
        insufficient_material(&self.board)
    }

    fn is_seventyfive_moves(&self) -> bool {
        self.halfmove_clock >= 150 && has_legal_moves(&self.board)
    }

    fn is_repetition(&self, count: u32) -> bool {
        repetition_count(&self.board, &self.history) >= count as usize
    }

    fn is_fivefold_repetition(&self) -> bool {
        repetition_count(&self.board, &self.history) >= 5
    }

    fn is_game_over(&self) -> bool {
        self.outcome().is_some()
    }

    fn outcome(&self) -> Option<(String, Option<bool>)> {
        if !self.board.checkers().is_empty() && !has_legal_moves(&self.board) {
            return Some((
                "checkmate".to_owned(),
                Some(self.board.side_to_move() != Color::White),
            ));
        }
        if insufficient_material(&self.board) {
            return Some(("insufficient material".to_owned(), None));
        }
        if !has_legal_moves(&self.board) {
            return Some(("stalemate".to_owned(), None));
        }
        if self.halfmove_clock >= 150 {
            return Some(("seventyfive moves".to_owned(), None));
        }
        if repetition_count(&self.board, &self.history) >= 5 {
            return Some(("fivefold repetition".to_owned(), None));
        }
        None
    }

    fn is_chess960(&self) -> bool {
        self.chess960
    }

    fn copy(&self) -> Self {
        self.clone()
    }

    fn perft(&self, py: Python<'_>, depth: u32) -> u64 {
        let board = self.board.clone();
        py.detach(|| perft_board(&board, depth))
    }
}

#[cfg(test)]
mod tests {
    use super::{
        castling_drag_move, chess960_index_for_fen, chess960_start_fen, format_uci, parse_fen,
        perft_board,
    };

    fn perft(fen: &str, depth: u32) -> u64 {
        let (board, _, _) = parse_fen(Some(fen)).unwrap();
        perft_board(&board, depth)
    }

    #[test]
    fn chess960_start_positions_match_their_index() {
        let standard = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
        assert_eq!(chess960_start_fen(518).unwrap(), standard);
        for index in [0u16, 1, 142, 517, 518, 959] {
            let fen = chess960_start_fen(index).unwrap();
            assert_eq!(chess960_index_for_fen(&fen), Some(index));
        }
    }

    #[test]
    fn chess960_king_two_square_drag_finds_the_rook_move() {
        let (board, _, _) = parse_fen(Some("rk5r/8/8/8/8/8/8/RK5R w KQkq - 0 1")).unwrap();
        let from = "b1".parse().unwrap();
        assert_eq!(
            castling_drag_move(&board, from, "g1".parse().unwrap()).map(format_uci),
            Some("b1h1".to_owned())
        );
        assert_eq!(
            castling_drag_move(&board, from, "c1".parse().unwrap()).map(format_uci),
            Some("b1a1".to_owned())
        );
        assert!(castling_drag_move(&board, from, "f1".parse().unwrap()).is_none());
    }

    #[test]
    fn startpos_perft() {
        let fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
        assert_eq!(perft(fen, 1), 20);
        assert_eq!(perft(fen, 2), 400);
        assert_eq!(perft(fen, 3), 8_902);
        assert_eq!(perft(fen, 4), 197_281);
    }

    #[test]
    fn kiwipete_perft() {
        let fen = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1";
        assert_eq!(perft(fen, 1), 48);
        assert_eq!(perft(fen, 2), 2_039);
        assert_eq!(perft(fen, 3), 97_862);
    }

    #[test]
    fn endgame_perft() {
        let fen = "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1";
        assert_eq!(perft(fen, 1), 14);
        assert_eq!(perft(fen, 2), 191);
        assert_eq!(perft(fen, 3), 2_812);
        assert_eq!(perft(fen, 4), 43_238);
    }
}
