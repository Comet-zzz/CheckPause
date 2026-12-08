use cozy_chess::{Board, Color, File, Move, Piece, Rank, Square};

use crate::{is_py_space, parse_header};

pub(crate) type Ply = (
    Option<usize>,
    usize,
    usize,
    Option<usize>,
    String,
    String,
    Vec<u32>,
);
pub(crate) type HeaderPairs = Vec<(String, String)>;
pub(crate) type ParsedGame = (HeaderPairs, String, Vec<Ply>, Option<String>);

const MAX_VARIATION_DEPTH: usize = 256;

const PY_KNIGHT: usize = 2;
const PY_BISHOP: usize = 3;
const PY_ROOK: usize = 4;
const PY_QUEEN: usize = 5;

struct SanParts {
    piece: Option<Piece>,
    file: Option<File>,
    rank: Option<Rank>,
    to: Square,
    promotion: Option<Piece>,
}

fn promo_code(piece: Piece) -> Option<usize> {
    match piece {
        Piece::Knight => Some(PY_KNIGHT),
        Piece::Bishop => Some(PY_BISHOP),
        Piece::Rook => Some(PY_ROOK),
        Piece::Queen => Some(PY_QUEEN),
        _ => None,
    }
}

fn piece_from(byte: u8) -> Option<Piece> {
    match byte {
        b'N' => Some(Piece::Knight),
        b'B' => Some(Piece::Bishop),
        b'R' => Some(Piece::Rook),
        b'Q' => Some(Piece::Queen),
        b'K' => Some(Piece::King),
        _ => None,
    }
}

fn file_from(byte: u8) -> Option<File> {
    match byte {
        b'a'..=b'h' => Some(File::index((byte - b'a') as usize)),
        _ => None,
    }
}

fn rank_from(byte: u8) -> Option<Rank> {
    match byte {
        b'1'..=b'8' => Some(Rank::index((byte - b'1') as usize)),
        _ => None,
    }
}

fn promotion_from(byte: u8) -> Option<Piece> {
    match byte {
        b'n' | b'N' => Some(Piece::Knight),
        b'b' | b'B' => Some(Piece::Bishop),
        b'r' | b'R' => Some(Piece::Rook),
        b'q' | b'Q' => Some(Piece::Queen),
        b'k' | b'K' => Some(Piece::King),
        _ => None,
    }
}

fn san_step(
    bytes: &[u8],
    index: usize,
    piece: Option<Piece>,
    file: Option<File>,
    rank: Option<Rank>,
    stage: u8,
) -> Option<SanParts> {
    match stage {
        0 => {
            if let Some(value) = bytes.get(index).and_then(|byte| piece_from(*byte)) {
                if let Some(parts) = san_step(bytes, index + 1, Some(value), file, rank, 1) {
                    return Some(parts);
                }
            }
            san_step(bytes, index, None, file, rank, 1)
        }
        1 => {
            if let Some(value) = bytes.get(index).and_then(|byte| file_from(*byte)) {
                if let Some(parts) = san_step(bytes, index + 1, piece, Some(value), rank, 2) {
                    return Some(parts);
                }
            }
            san_step(bytes, index, piece, None, rank, 2)
        }
        2 => {
            if let Some(value) = bytes.get(index).and_then(|byte| rank_from(*byte)) {
                if let Some(parts) = san_step(bytes, index + 1, piece, file, Some(value), 3) {
                    return Some(parts);
                }
            }
            san_step(bytes, index, piece, file, None, 3)
        }
        3 => {
            if bytes.get(index).is_some_and(|byte| matches!(byte, b'-' | b'x')) {
                if let Some(parts) = san_step(bytes, index + 1, piece, file, rank, 4) {
                    return Some(parts);
                }
            }
            san_step(bytes, index, piece, file, rank, 4)
        }
        _ => {
            let to_file = file_from(*bytes.get(index)?)?;
            let to_rank = rank_from(*bytes.get(index + 1)?)?;
            let to = Square::new(to_file, to_rank);
            let rest = index + 2;
            let (promotion, complete) = if rest == bytes.len() {
                (None, true)
            } else if bytes[rest] == b'=' {
                match bytes.get(rest + 1).and_then(|byte| promotion_from(*byte)) {
                    Some(piece) if rest + 2 == bytes.len() => (Some(piece), true),
                    _ => (None, false),
                }
            } else if rest + 1 == bytes.len() {
                match promotion_from(bytes[rest]) {
                    Some(piece) => (Some(piece), true),
                    None => (None, false),
                }
            } else {
                (None, false)
            };
            complete.then_some(SanParts {
                piece,
                file,
                rank,
                to,
                promotion,
            })
        }
    }
}

fn parse_san_parts(san: &str) -> Option<SanParts> {
    san_step(san.as_bytes(), 0, None, None, None, 0)
}

fn legal_moves(board: &Board) -> Vec<Move> {
    let mut moves = Vec::with_capacity(64);
    board.generate_moves(|piece_moves| {
        moves.extend(piece_moves);
        false
    });
    moves
}

fn resolve_castle(board: &Board, kingside: bool) -> Option<Move> {
    let color = board.side_to_move();
    legal_moves(board).into_iter().find(|candidate| {
        board.piece_on(candidate.from) == Some(Piece::King)
            && board.color_on(candidate.from) == Some(color)
            && board.piece_on(candidate.to) == Some(Piece::Rook)
            && board.color_on(candidate.to) == Some(color)
            && if kingside {
                candidate.to.file() > candidate.from.file()
            } else {
                candidate.to.file() < candidate.from.file()
            }
    })
}

fn python_move(board: &Board, mv: Move) -> Move {
    let castle = board.piece_on(mv.from) == Some(Piece::King)
        && board.piece_on(mv.to) == Some(Piece::Rook)
        && board.color_on(mv.to) == board.color_on(mv.from);
    if castle {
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
    } else {
        mv
    }
}

fn resolve_san(board: &Board, san: &str) -> Option<Move> {
    let stripped = san
        .strip_suffix('+')
        .or_else(|| san.strip_suffix('#'))
        .unwrap_or(san);
    match stripped {
        "O-O" | "0-0" => return resolve_castle(board, true),
        "O-O-O" | "0-0-0" => return resolve_castle(board, false),
        _ => {}
    }
    let parts = parse_san_parts(stripped)?;
    let color = board.side_to_move();
    let moves = legal_moves(board);

    if parts.piece.is_none() && parts.file.is_some() && parts.rank.is_some() {
        let from = Square::new(parts.file?, parts.rank?);
        let mut matched = None;
        for candidate in moves {
            let exposed = python_move(board, candidate);
            if exposed.from == from
                && exposed.to == parts.to
                && exposed.promotion == parts.promotion
            {
                if matched.is_some() {
                    return None;
                }
                matched = Some(candidate);
            }
        }
        return matched;
    }

    let piece_type = parts.piece.unwrap_or(Piece::Pawn);
    let mut matched = None;
    for candidate in moves {
        if board.piece_on(candidate.from) != Some(piece_type)
            || board.color_on(candidate.from) != Some(color)
            || python_move(board, candidate).to != parts.to
            || candidate.promotion != parts.promotion
        {
            continue;
        }
        if let Some(file) = parts.file {
            if candidate.from.file() != file {
                continue;
            }
        }
        if let Some(rank) = parts.rank {
            if candidate.from.rank() != rank {
                continue;
            }
        }
        if parts.piece.is_none()
            && parts.file.is_none()
            && candidate.from.file() != parts.to.file()
        {
            continue;
        }
        if matched.is_some() {
            return None;
        }
        matched = Some(candidate);
    }
    matched
}

fn append_comment(target: &mut String, text: &str) {
    if text.is_empty() {
        return;
    }
    if !target.is_empty() {
        target.push(' ');
    }
    target.push_str(text);
}

fn is_word_break(character: char) -> bool {
    character.is_whitespace()
        || matches!(
            character,
            '{' | '}' | '(' | ')' | '$' | ';' | '*' | '!' | '?' | ',' | '[' | ']' | '.' | ':'
        )
}

fn is_result(token: &str) -> bool {
    matches!(token, "1-0" | "0-1" | "1/2-1/2")
}

fn nag_code(symbol: &str) -> Option<u32> {
    match symbol {
        "!" => Some(1),
        "?" => Some(2),
        "!!" => Some(3),
        "??" => Some(4),
        "!?" => Some(5),
        "?!" => Some(6),
        _ => None,
    }
}

fn parse_movetext(
    text: &str,
    start: usize,
    board: Board,
    header_result: &str,
) -> Option<(Vec<Ply>, String, Option<String>)> {
    struct Level {
        depth: usize,
        node: Option<usize>,
        board: Board,
        previous: Option<Board>,
    }

    let mut pos = start;
    if pos == 0 && text.starts_with('\u{feff}') {
        pos = '\u{feff}'.len_utf8();
    }
    let mut fresh = true;
    let mut stack: Vec<Level> = vec![Level {
        depth: 0,
        node: None,
        board,
        previous: None,
    }];
    let mut parents: Vec<Option<usize>> = Vec::new();
    let mut plies: Vec<Ply> = Vec::new();
    let mut starting_comment = String::new();
    let mut root_comment = String::new();
    let mut result: Option<String> = None;
    let mut in_variation = false;

    while pos < text.len() {
        if fresh {
            let line_end = text[pos..]
                .find('\n')
                .map_or(text.len(), |offset| pos + offset);
            let line = &text[pos..line_end];
            if line.chars().all(is_py_space) {
                break;
            }
            if line.starts_with('%') {
                pos = if line_end < text.len() {
                    line_end + 1
                } else {
                    text.len()
                };
                continue;
            }
            fresh = false;
        }

        let character = text[pos..].chars().next()?;
        match character {
            '\n' => {
                pos += 1;
                fresh = true;
            }
            '{' => {
                let mut token_start = pos + 1;
                if text[token_start..].starts_with(' ') {
                    token_start += 1;
                }
                let (comment, next) = match text[token_start..].find('}') {
                    Some(offset) => {
                        let close = token_start + offset;
                        let end = if close > token_start
                            && text.as_bytes().get(close - 1) == Some(&b' ')
                        {
                            close - 1
                        } else {
                            close
                        };
                        (text[token_start..end].to_owned(), close + 1)
                    }
                    None => (text[token_start..].to_owned(), text.len()),
                };
                pos = next;
                if in_variation || stack.last()?.node.is_none() {
                    match stack.last()?.node {
                        Some(index) => append_comment(&mut plies[index].5, &comment),
                        None => append_comment(&mut root_comment, &comment),
                    }
                } else {
                    append_comment(&mut starting_comment, &comment);
                }
            }
            ';' => {
                pos = text[pos..]
                    .find('\n')
                    .map_or(text.len(), |offset| pos + offset + 1);
                fresh = true;
            }
            '(' => {
                pos += 1;
                let current = stack.last()?;
                if current.depth >= 1 {
                    if stack.len() >= MAX_VARIATION_DEPTH {
                        return None;
                    }
                    let parent = current.node.and_then(|index| parents[index]);
                    let previous = current.previous.clone()?;
                    let depth = current.depth - 1;
                    stack.push(Level {
                        depth,
                        node: parent,
                        board: previous,
                        previous: None,
                    });
                    in_variation = false;
                }
            }
            ')' => {
                pos += 1;
                if stack.len() > 1 {
                    stack.pop();
                }
            }
            '$' => {
                pos += 1;
                let digits = pos;
                while pos < text.len() && text.as_bytes()[pos].is_ascii_digit() {
                    pos += 1;
                }
                if pos == digits {
                    return None;
                }
                let nag: u32 = text[digits..pos].parse().ok()?;
                let index = stack.last()?.node?;
                plies[index].6.push(nag);
            }
            '!' | '?' => {
                let mut symbol = String::new();
                for _ in 0..2 {
                    match text.as_bytes().get(pos) {
                        Some(b'!') => symbol.push('!'),
                        Some(b'?') => symbol.push('?'),
                        _ => break,
                    }
                    pos += 1;
                }
                let nag = nag_code(&symbol)?;
                let index = stack.last()?.node?;
                plies[index].6.push(nag);
            }
            '*' => {
                pos += 1;
                if stack.len() != 1 {
                    return None;
                }
                if header_result == "*" && result.is_none() {
                    result = Some("*".to_owned());
                }
            }
            _ => {
                let word_start = pos;
                while pos < text.len() {
                    let next = text[pos..].chars().next()?;
                    if is_word_break(next) {
                        break;
                    }
                    pos += next.len_utf8();
                }
                if pos == word_start {
                    pos += character.len_utf8();
                    continue;
                }
                let word = &text[word_start..pos];
                if is_result(word) {
                    if stack.len() != 1 {
                        return None;
                    }
                    if header_result == "*" && result.is_none() {
                        result = Some(word.to_owned());
                    }
                    continue;
                }
                if word.bytes().all(|byte| byte.is_ascii_digit()) {
                    if word == "0000" {
                        return None;
                    }
                    continue;
                }
                let level = stack.last()?;
                let mv = resolve_san(&level.board, word)?;
                let exposed = python_move(&level.board, mv);
                let parent = level.node;
                let next_depth = level.depth + 1;
                let index = plies.len();
                plies.push((
                    parent,
                    exposed.from as usize,
                    exposed.to as usize,
                    exposed.promotion.and_then(promo_code),
                    std::mem::take(&mut starting_comment),
                    String::new(),
                    Vec::new(),
                ));
                parents.push(parent);
                let level = stack.last_mut()?;
                level.previous = Some(level.board.clone());
                level.board.try_play(mv).ok()?;
                level.depth = next_depth;
                level.node = Some(index);
                in_variation = true;
            }
        }
    }

    Some((plies, root_comment, result))
}

pub(crate) fn parse_pgn(text: &str) -> Option<ParsedGame> {
    let mut lines: Vec<(usize, &str)> = Vec::new();
    let mut offset = 0usize;
    for line in text.split_inclusive('\n') {
        lines.push((offset, line));
        offset += line.len();
    }
    let content = |index: usize| {
        let line = lines[index].1.trim_end_matches(['\r', '\n']);
        if index == 0 {
            line.trim_start_matches('\u{feff}')
        } else {
            line
        }
    };

    let mut index = 0usize;
    while index < lines.len() {
        let line = content(index);
        if line.trim().is_empty() || line.starts_with('%') || line.starts_with(';') {
            index += 1;
        } else {
            break;
        }
    }

    let mut headers: HeaderPairs = Vec::new();
    let mut found = false;
    let mut empty_lines = 0usize;
    let mut movetext_start = text.len();
    while index < lines.len() {
        let (start, raw) = lines[index];
        let line = content(index);
        if line.starts_with('%') || line.starts_with(';') {
            index += 1;
            continue;
        }
        if empty_lines < 1 && line.trim().is_empty() {
            empty_lines += 1;
            index += 1;
            continue;
        }
        found = true;
        if !line.starts_with('[') {
            movetext_start = start;
            break;
        }
        empty_lines = 0;
        if let Some(pair) = parse_header(line) {
            headers.push(pair);
        }
        index += 1;
        movetext_start = start + raw.len();
    }

    if !found {
        return None;
    }

    let mut header_result = "*".to_owned();
    let mut fen = None;
    for (key, value) in &headers {
        if key == "Result" {
            header_result = value.clone();
        }
        if key == "Variant" && !value.trim().eq_ignore_ascii_case("standard") {
            return None;
        }
        if key == "FEN" {
            fen = Some(value.trim().to_owned());
        }
    }

    let board = match fen {
        Some(fen) => {
            let fields: Vec<&str> = fen.split_whitespace().collect();
            if fields.len() < 4
                || !fields[2]
                    .chars()
                    .all(|character| matches!(character, 'K' | 'Q' | 'k' | 'q' | '-'))
            {
                return None;
            }
            let board = Board::from_fen(&fen, false).ok()?;
            for right in fields[2].chars() {
                let (king, rook, color) = match right {
                    'K' => (Square::E1, Square::H1, Color::White),
                    'Q' => (Square::E1, Square::A1, Color::White),
                    'k' => (Square::E8, Square::H8, Color::Black),
                    'q' => (Square::E8, Square::A8, Color::Black),
                    _ => continue,
                };
                if board.piece_on(king) != Some(Piece::King)
                    || board.color_on(king) != Some(color)
                    || board.piece_on(rook) != Some(Piece::Rook)
                    || board.color_on(rook) != Some(color)
                {
                    return None;
                }
            }
            board
        }
        None => Board::startpos(),
    };

    let (plies, root_comment, result) = parse_movetext(text, movetext_start, board, &header_result)?;
    Some((headers, root_comment, plies, result))
}

#[cfg(test)]
mod tests {
    use super::{parse_pgn, Ply};

    fn parsed(text: &str) -> (Vec<(String, String)>, String, Vec<Ply>, Option<String>) {
        parse_pgn(text).expect("game should parse")
    }

    fn plies(text: &str) -> Vec<Ply> {
        parsed(text).2
    }

    #[test]
    fn parses_a_mainline() {
        let moves = plies("1. e4 e5 2. Nf3 Nc6 *");
        assert_eq!(
            moves
                .iter()
                .map(|ply| (ply.0, ply.1, ply.2))
                .collect::<Vec<_>>(),
            vec![
                (None, 12, 28),
                (Some(0), 52, 36),
                (Some(1), 6, 21),
                (Some(2), 57, 42),
            ]
        );
    }

    #[test]
    fn variation_moves_are_siblings() {
        let moves = plies("1. e4 e5 (1... c5 2. Nf3) 2. Nf3");
        assert_eq!(
            moves
                .iter()
                .map(|ply| (ply.0, ply.1, ply.2))
                .collect::<Vec<_>>(),
            vec![
                (None, 12, 28),
                (Some(0), 52, 36),
                (Some(0), 50, 34),
                (Some(2), 6, 21),
                (Some(1), 6, 21),
            ]
        );
    }

    #[test]
    fn keeps_comments_starting_comments_and_nags() {
        let moves = plies("1. e4 e5 ( {cue} 1... c5 ) 2. Nf3!? {best} Nc6 $4 *");
        assert_eq!(moves[2].4, "cue");
        assert_eq!(moves[2].5, "");
        assert_eq!(moves[3].6, vec![5]);
        assert_eq!(moves[3].5, "best");
        assert_eq!(moves[4].6, vec![4]);
    }

    #[test]
    fn emits_standard_castling_squares() {
        let text = "[FEN \"r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1\"]\n\n1. O-O O-O-O";
        let moves = plies(text);
        assert_eq!((moves[0].1, moves[0].2), (4, 6));
        assert_eq!((moves[1].1, moves[1].2), (60, 58));
    }

    #[test]
    fn records_the_first_result_token() {
        let (_, _, _, result) = parsed("1. e4 1-0 e5");
        assert_eq!(result.as_deref(), Some("1-0"));
        let (_, _, _, result) = parsed("1. e4 1-0 0-1");
        assert_eq!(result.as_deref(), Some("1-0"));
        let (_, _, _, result) = parsed("[Result \"0-1\"]\n\n1. e4 e5 *");
        assert_eq!(result, None);
    }

    #[test]
    fn bails_out_on_anything_python_should_handle() {
        assert!(parse_pgn("1. e4 e5 2. Ke3").is_none());
        assert!(parse_pgn("1. e4 -- e5").is_none());
        assert!(parse_pgn("[Variant \"Atomic\"]\n\n1. e4 e5").is_none());
        assert!(parse_pgn(
            "[FEN \"r3k2r/8/8/8/8/8/8/R3K2R w HAha - 0 1\"]\n\n1. O-O"
        )
        .is_none());
        assert!(parse_pgn(
            "[FEN \"4k3/8/8/8/8/8/8/4K2R w K - 0 1\"]\n\n1. O-O"
        )
        .is_some());
    }

    #[test]
    fn keeps_unicode_comments() {
        let moves = plies("1. e4 {中文注释} e5 *");
        assert_eq!(moves[0].5, "中文注释");
    }
}
