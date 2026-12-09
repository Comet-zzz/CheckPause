use std::fs::File;
use std::io::{BufRead, BufReader, Seek, SeekFrom};

use pyo3::prelude::*;

/// Lazy offset index and line reader for a JSONL puzzle collection.
///
/// It keeps one file handle open so jumping between puzzles does not reopen
/// the collection on every request.
#[pyclass(module = "_checkpause_native")]
pub struct PuzzleReader {
    path: String,
    file: Option<File>,
    offsets: Vec<u64>,
    loaded: bool,
}

impl PuzzleReader {
    fn ensure(&mut self) {
        if self.loaded {
            return;
        }
        self.loaded = true;
        let Ok(file) = File::open(&self.path) else {
            return;
        };
        let mut reader = BufReader::new(file);
        let mut offsets = Vec::new();
        let mut position = 0u64;
        let mut buffer = Vec::new();
        loop {
            buffer.clear();
            match reader.read_until(b'\n', &mut buffer) {
                Ok(0) => break,
                Ok(size) => {
                    if !buffer.iter().all(|byte| byte.is_ascii_whitespace()) {
                        offsets.push(position);
                    }
                    position += size as u64;
                }
                Err(_) => {
                    offsets.clear();
                    break;
                }
            }
        }
        drop(reader);
        self.offsets = offsets;
        self.file = File::open(&self.path).ok();
    }

    fn read_at(&mut self, index: usize) -> Option<String> {
        self.ensure();
        let offset = *self.offsets.get(index)?;
        let file = self.file.as_mut()?;
        file.seek(SeekFrom::Start(offset)).ok()?;
        let mut reader = BufReader::new(file);
        let mut buffer = Vec::new();
        reader.read_until(b'\n', &mut buffer).ok()?;
        if buffer.is_empty() {
            return None;
        }
        String::from_utf8(buffer).ok()
    }
}

#[pymethods]
impl PuzzleReader {
    #[new]
    fn new(path: &str) -> Self {
        Self {
            path: path.to_owned(),
            file: None,
            offsets: Vec::new(),
            loaded: false,
        }
    }

    fn count(&mut self) -> usize {
        self.ensure();
        self.offsets.len()
    }

    fn line(&mut self, index: isize) -> Option<String> {
        if index < 0 {
            return None;
        }
        self.read_at(index as usize)
    }

    fn read_range(&mut self, start: isize, limit: usize) -> Vec<(usize, String)> {
        if start < 0 {
            return Vec::new();
        }
        self.ensure();
        let start = start as usize;
        let end = start.saturating_add(limit).min(self.offsets.len());
        let mut lines = Vec::new();
        for index in start..end {
            if let Some(line) = self.read_at(index) {
                lines.push((index, line));
            }
        }
        lines
    }
}
