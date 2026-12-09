use cozy_chess::{BitBoard, Board, Color, Move, Piece, Square};
use cozy_chess_types::{get_bishop_moves_slow, get_rook_moves_slow};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

use crate::position::{all_legal_moves, parse_fen, parse_uci};

const EXCELLENT_MAX: f64 = 2.0;
const GOOD_MAX: f64 = 5.0;
const INACCURACY_MAX: f64 = 10.0;
const MISTAKE_MAX: f64 = 20.0;
const BEST_MAX: f64 = 1.0;
const SECOND_BEST_MIN: f64 = 20.0;
const ADVANTAGE_MIN: f64 = 65.0;
const MISS_BEFORE_MIN: f64 = 90.0;
const MISS_DROP_MIN: f64 = 15.0;
const BRILLIANT_MIN_WIN: f64 = 50.0;
const BRILLIANT_MAX_WIN: f64 = 97.0;
const WIN_SLOPE: f64 = 0.00368208;

const KNIGHT_OFFSETS: [(i8, i8); 8] = [
    (1, 2),
    (2, 1),
    (2, -1),
    (1, -2),
    (-1, -2),
    (-2, -1),
    (-2, 1),
    (-1, 2),
];

const KING_OFFSETS: [(i8, i8); 8] = [
    (1, 0),
    (1, 1),
    (0, 1),
    (-1, 1),
    (-1, 0),
    (-1, -1),
    (0, -1),
    (1, -1),
];

type Eval = (Option<f64>, Option<i64>);

fn piece_value(piece: Piece) -> i32 {
    match piece {
        Piece::Pawn => 1,
        Piece::Knight => 3,
        Piece::Bishop => 3,
        Piece::Rook => 5,
        Piece::Queen => 9,
        Piece::King => 0,
    }
}

fn win_percent_value(cp: Option<f64>, mate: Option<i64>) -> Option<f64> {
    if let Some(mate) = mate {
        return Some(if mate > 0 { 100.0 } else { 0.0 });
    }
    let cp = cp?;
    Some(50.0 + 50.0 * (2.0 / (1.0 + (-WIN_SLOPE * cp).exp()) - 1.0))
}

fn side_win(eval: Eval, white_to_move: bool) -> Option<f64> {
    let white = win_percent_value(eval.0, eval.1)?;
    Some(if white_to_move { white } else { 100.0 - white })
}

fn mover_mate(mate: Option<i64>, white_to_move: bool) -> Option<i64> {
    mate.map(|value| if white_to_move { value } else { -value })
}

pub(crate) fn attackers(board: &Board, color: Color, target: Square) -> BitBoard {
    let mut result = BitBoard::EMPTY;
    let rank_delta = if color == Color::White { -1 } else { 1 };
    for file_delta in [-1i8, 1] {
        if let Some(square) = target.try_offset(file_delta, rank_delta) {
            if board.piece_on(square) == Some(Piece::Pawn) && board.color_on(square) == Some(color)
            {
                result |= square.bitboard();
            }
        }
    }
    for (file_delta, rank_delta) in KNIGHT_OFFSETS {
        if let Some(square) = target.try_offset(file_delta, rank_delta) {
            if board.piece_on(square) == Some(Piece::Knight)
                && board.color_on(square) == Some(color)
            {
                result |= square.bitboard();
            }
        }
    }
    for (file_delta, rank_delta) in KING_OFFSETS {
        if let Some(square) = target.try_offset(file_delta, rank_delta) {
            if board.piece_on(square) == Some(Piece::King) && board.color_on(square) == Some(color)
            {
                result |= square.bitboard();
            }
        }
    }
    let occupied = board.occupied();
    let sliders = board.colors(color)
        & (board.pieces(Piece::Rook) | board.pieces(Piece::Queen))
        & get_rook_moves_slow(target, occupied);
    let diagonals = board.colors(color)
        & (board.pieces(Piece::Bishop) | board.pieces(Piece::Queen))
        & get_bishop_moves_slow(target, occupied);
    result | sliders | diagonals
}

fn square_piece_value(board: &Board, square: Square) -> i32 {
    board.piece_on(square).map(piece_value).unwrap_or(0)
}

fn has_legal_moves(board: &Board) -> bool {
    board.generate_moves(|_| true)
}

fn is_sacrifice(board: &Board, mv: Move) -> bool {
    let Some(piece) = board.piece_on(mv.from) else {
        return false;
    };
    let moved_value = piece_value(piece);
    let mut after = board.clone();
    after.play(mv);
    if after.checkers().len() > 0 && !has_legal_moves(&after) {
        return false;
    }
    let enemy_attackers = attackers(&after, after.side_to_move(), mv.to);
    if enemy_attackers.len() == 0 {
        return false;
    }
    let cheapest = enemy_attackers
        .into_iter()
        .map(|square| square_piece_value(&after, square))
        .min()
        .unwrap_or(0);
    let defenders = attackers(&after, !after.side_to_move(), mv.to);
    if defenders.len() == 0 {
        return moved_value >= 1 && cheapest < moved_value;
    }
    let cheapest_defender = defenders
        .into_iter()
        .map(|square| square_piece_value(&after, square))
        .min()
        .unwrap_or(0);
    cheapest < moved_value && cheapest < cheapest_defender
}

fn is_brilliant(board: &Board, mv: Move, win_before: f64, win_after: f64) -> bool {
    if win_before > BRILLIANT_MAX_WIN || win_after < BRILLIANT_MIN_WIN {
        return false;
    }
    if win_after > BRILLIANT_MAX_WIN {
        return false;
    }
    is_sacrifice(board, mv)
}

fn second_best_loss(alts: &[Eval], win_before: f64, white_to_move: bool) -> Option<f64> {
    let mut wins: Vec<f64> = alts
        .iter()
        .filter_map(|eval| side_win(*eval, white_to_move))
        .collect();
    if wins.len() < 2 {
        return None;
    }
    wins.sort_by(|left, right| right.total_cmp(left));
    Some(win_before - wins[1])
}

fn is_miss(
    win_before: f64,
    win_after: f64,
    mate_before: Option<i64>,
    mate_after: Option<i64>,
) -> bool {
    let had_mate = mate_before.is_some_and(|mate| mate > 0);
    let kept_mate = mate_after.is_some_and(|mate| mate > 0);
    if had_mate && !kept_mate {
        return true;
    }
    win_before >= MISS_BEFORE_MIN && win_before - win_after >= MISS_DROP_MIN
}

fn fallback_label(move_score: Option<f64>) -> String {
    let Some(score) = move_score else {
        return "Good".to_owned();
    };
    if score >= 1.0 {
        "Best"
    } else if score >= 0.75 {
        "Excellent"
    } else if score >= 0.5 {
        "Good"
    } else if score >= 0.25 {
        "Inaccuracy"
    } else {
        "Mistake"
    }
    .to_owned()
}

fn mating_label(board: &Board, mv: Move, before: Eval, white_to_move: bool) -> String {
    let win_before = side_win(before, white_to_move);
    if win_before.is_some_and(|win| is_brilliant(board, mv, win, 100.0)) {
        return "Brilliant".to_owned();
    }
    "Best".to_owned()
}

fn classify(
    board: &Board,
    mv: Move,
    uci: &str,
    book: bool,
    move_score: Option<f64>,
    legal_count: Option<usize>,
    best_move: Option<&str>,
    before: Eval,
    after: Eval,
    alts: &[Eval],
) -> String {
    if book {
        return "Book".to_owned();
    }
    let legal = legal_count.unwrap_or_else(|| all_legal_moves(board).len());
    if legal == 1 {
        return "Forced".to_owned();
    }

    let white_to_move = board.side_to_move() == Color::White;

    let mut after_board = board.clone();
    after_board.play(mv);
    if after_board.checkers().len() > 0 && !has_legal_moves(&after_board) {
        return mating_label(board, mv, before, white_to_move);
    }

    let (Some(win_before), Some(win_after)) = (
        side_win(before, white_to_move),
        side_win(after, white_to_move),
    ) else {
        return fallback_label(move_score);
    };

    let loss = (win_before - win_after).max(0.0);
    let is_best = best_move.is_some_and(|best| best == uci);

    if is_best && loss <= BEST_MAX {
        if is_brilliant(board, mv, win_before, win_after) {
            return "Brilliant".to_owned();
        }
        if let Some(second_loss) = second_best_loss(alts, win_before, white_to_move) {
            if second_loss >= SECOND_BEST_MIN {
                return if win_after >= ADVANTAGE_MIN {
                    "Great"
                } else {
                    "Only move"
                }
                .to_owned();
            }
        }
        return "Best".to_owned();
    }

    let mate_before = mover_mate(before.1, white_to_move);
    let mate_after = mover_mate(after.1, white_to_move);
    if is_miss(win_before, win_after, mate_before, mate_after) {
        return "Miss".to_owned();
    }

    if loss <= EXCELLENT_MAX {
        "Excellent"
    } else if loss <= GOOD_MAX {
        "Good"
    } else if loss <= INACCURACY_MAX {
        "Inaccuracy"
    } else if loss <= MISTAKE_MAX {
        "Mistake"
    } else {
        "Blunder"
    }
    .to_owned()
}

#[pyfunction]
pub fn win_percent(cp: Option<f64>, mate: Option<i64>) -> Option<f64> {
    win_percent_value(cp, mate)
}

#[pyfunction]
#[allow(clippy::too_many_arguments)]
pub fn classify_move(
    fen: &str,
    uci: &str,
    book: bool,
    move_score: Option<f64>,
    legal_count: Option<usize>,
    best_move: Option<&str>,
    before_cp: Option<f64>,
    before_mate: Option<i64>,
    after_cp: Option<f64>,
    after_mate: Option<i64>,
    alts: Vec<(Option<f64>, Option<i64>)>,
    chess960: bool,
) -> PyResult<String> {
    let (board, _, _) = parse_fen(Some(fen)).map_err(PyValueError::new_err)?;
    let (mv, _) = parse_uci(&board, uci, chess960)
        .ok_or_else(|| PyValueError::new_err(format!("illegal move: {uci}")))?;
    Ok(classify(
        &board,
        mv,
        uci,
        book,
        move_score,
        legal_count,
        best_move,
        (before_cp, before_mate),
        (after_cp, after_mate),
        &alts,
    ))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn win_percent_matches_the_curve() {
        assert!((win_percent_value(Some(0.0), None).unwrap() - 50.0).abs() < 1e-9);
        assert!(win_percent_value(Some(300.0), None).unwrap() > 50.0);
        assert!(win_percent_value(Some(-300.0), None).unwrap() < 50.0);
        assert_eq!(win_percent_value(None, Some(3)), Some(100.0));
        assert_eq!(win_percent_value(None, Some(-2)), Some(0.0));
        assert_eq!(win_percent_value(None, None), None);
    }

    #[test]
    fn best_and_fallback_labels() {
        let (board, _, _) = parse_fen(Some(
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        ))
        .unwrap();
        let (mv, _) = parse_uci(&board, "e2e4", false).unwrap();
        let label = classify(
            &board,
            mv,
            "e2e4",
            false,
            None,
            Some(20),
            Some("e2e4"),
            (Some(0.0), None),
            (Some(0.0), None),
            &[],
        );
        assert_eq!(label, "Best");

        let label = classify(
            &board,
            mv,
            "e2e4",
            false,
            None,
            Some(20),
            Some("e2e4"),
            (None, None),
            (None, None),
            &[],
        );
        assert_eq!(label, "Good");
    }

    #[test]
    fn sacrifice_is_detected_for_brilliant() {
        let (board, _, _) = parse_fen(Some("4k3/8/7p/8/5B2/8/8/4K3 w - - 0 1")).unwrap();
        let (mv, _) = parse_uci(&board, "f4g5", false).unwrap();
        assert!(is_sacrifice(&board, mv));
        let label = classify(
            &board,
            mv,
            "f4g5",
            false,
            None,
            Some(20),
            Some("f4g5"),
            (Some(0.0), None),
            (Some(0.0), None),
            &[],
        );
        assert_eq!(label, "Brilliant");
    }
}
