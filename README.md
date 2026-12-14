# ♟️ CheckPause

<a href="https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause_Setup_2.4.0.zip"><img alt="Windows x64" src="https://img.shields.io/badge/Windows-x64-0078D4?style=for-the-badge&logo=data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPHBhdGggZmlsbD0iI2ZmZiIgZD0iTTAgMGgxMS40djExLjRIMHptMTIuNiAwSDI0djExLjRIMTIuNnpNMCAxMi42aDExLjRWMjRIMHptMTIuNiAwSDI0VjI0SDEyLjZ6Ii8%2BPC9zdmc%2B"></a>
<a href="https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause-2.4.0-linux-x64.tar.gz"><img alt="Linux x64" src="https://img.shields.io/badge/Linux-x64-FCC624?style=for-the-badge&logo=linux&logoColor=black"></a>
[![license](https://img.shields.io/badge/license-Proprietary-lightgrey?style=for-the-badge)](LICENSE)
[![Chinese](https://img.shields.io/badge/%E4%B8%AD%E6%96%87-brown?style=for-the-badge)](README.zh-CN.md)
[![English](https://img.shields.io/badge/English-blue?style=for-the-badge)](README.md)
[![Русский](https://img.shields.io/badge/%D0%A0%D1%83%D1%81%D1%81%D0%BA%D0%B8%D0%B9-red?style=for-the-badge)](README.ru.md)

CheckPause uses Stockfish for analysis, then lets any OpenAI-compatible model translate the engine data into natural-language explanations. It also includes puzzles, lessons, and play.

![CheckPause reviewing a game: engine arrows on the board, move labels in the list, and the accuracy summary](docs/readme/en/analysis.png)

---

## ✨ Features

### ♟️ Free analysis and move ratings

![Review workspace: engine arrows on the board, move labels, and the result strip](docs/readme/en/analysis.png)

- Stockfish scores every ply in the background, with a live progress bar and a stop button; the bundled Polyglot opening book recognises book moves and skips the engine.
- Grade every move — Brilliant, Great, Best, Excellent, Good, Book, Forced, Only move, Inaccuracy, Mistake, Miss, Blunder — and rate the whole game's accuracy.
- The board, move list and result strip share one review workspace; the strip shows accuracy and per-grade counts, lets you filter White/Black, and you can browse moves by click or mouse wheel.
- Standard chess and Chess960 are both supported: load any of the 960 start positions by index, or import a Chess960 PGN and its setup index is restored automatically.
- Re-analyse at a chosen depth; statistics and AI notes open in side sheets without leaving the review.

### 💬 Ask the engine data in plain language

![Asking the coach why a knight sacrifice still favours White](docs/readme/en/chat.png)

- Engine data is passed to the model as context, so answers stay grounded in the position and engine evaluation.
- Ask about any move: "Wasn't 10.Nxb5 just losing a knight?"
- Works with OpenAI, OpenRouter, and local models — anything that speaks the OpenAI API.

### 🧩 Train with puzzles

![Online puzzles: rating, daily puzzle, and challenge modes](docs/readme/en/puzzle.png)

- With a cloud account, use online puzzles; offline, use the curated sample or import your own Lichess CSV or FEN-based PGN collections.
- Correct/wrong feedback with automatic opponent replies, hint arrows and retry; rating and themes shown per puzzle.
- A cloud account syncs your puzzle rating and mistakes.
- The Records page shows your online rating, practice history, and theme performance.

![Puzzle records: online rating, practice stats, and theme performance](docs/readme/en/puzzle_records.png)

### 🎮 Play

![Play panel: 3D chess clock and the streamlined setup panel](docs/readme/en/play.png)

- A 100–3000 ELO slider; 1320 and above is calibrated by Stockfish's own Elo limiter, and below that Skill Level and a node budget approximate it.
- Common time controls (1+0 through 30+0, with increments or unlimited), White or Black, and selectable openings and endgames; standard rules or Chess960.
- The game area splits into opponent info, status and action buttons, with 3D clock keys for both sides; in-game actions are icon-only and include draw, undo and resign.
- After the game, rematch or send it to analysis in one click; Stockfish is preloaded when the game starts, and board flipping is disabled until White moves.

### 🎓 Learn the basics

- Board-plus-side-panel interactive lessons grouped by topic; each step explains the idea, then asks you to play the correct move.
- Lesson progress is saved locally, so you can continue next time.

### 📈 Records

![Statistics page: accuracy ring and timeline records](docs/readme/en/stats.png)

- A compact accuracy ring beside the avatar sits above timeline cards of per-game results.
- Select multiple records and delete them in bulk, keeping the history easy to scan.

### ☁️ Optional cloud account

- Sign in to sync puzzle rating and mistakes and use the hosted AI tier; account info and a collapsible top-up section live in one account dialog.

### 🔒 Private by design

- Local engine analysis and your API key stay on your machine. Cloud features (hosted AI, online puzzles, account sync) send only the data needed for those features to checkpause.com.

---

## 🚀 Quick Start

Requirements: Windows 10/11 (x64) or Linux (x64, glibc 2.35+ / Ubuntu 22.04 or newer). No Python needed — Stockfish, the opening book and all assets are bundled.

### Windows users

1. Get `CheckPause_Setup_2.4.0.zip` from the Download section at the end of this file, then extract it to get `CheckPause_Setup_2.4.0.exe`.
2. Run the installer and follow the prompts — no administrator rights needed, and a desktop shortcut is optional.
3. Launch CheckPause from the desktop or Start Menu; the first launch lets you sign in to a cloud account, create one, or continue offline.
4. Open the gear menu in the side rail → API settings... and fill in the API key, base URL and model name for an OpenAI-compatible endpoint (for example DeepSeek).
5. Open or paste a PGN in the Panel module, click Analyze, then review the move notes, accuracy and stats in the review workspace or open the chat sheet to ask the AI.

> Analysis and board features work without an API key; only AI chat needs one.

![First launch: sign in to a cloud account, create one, or continue offline](docs/readme/en/welcome.png)

### Linux users

1. Get `CheckPause-2.4.0-linux-x64.tar.gz` from the Download section at the end of this file and extract it.
2. Run `./CheckPause-2.4.0-linux-x64/CheckPause`; if the executable bit was lost, run `chmod +x CheckPause-2.4.0-linux-x64/CheckPause` first.
3. Requires a 64-bit Linux desktop with glibc 2.35+ (Ubuntu 22.04 or newer) and X11 or Wayland. Stockfish and all assets are bundled.

---

## ⚙️ Configuration and data

- The side-rail gear menu → API settings... is the bring-your-own-key path: enter the API key, base URL and model name for any OpenAI-compatible service. Signing in to a cloud account switches the app to the hosted tier instead.
- User data lives in `%APPDATA%\CheckPause\` on Windows and `~/.checkpause/` on Linux: `profile.json` (username, language, theme, appearance, history), `settings.json` (non-secret settings), and `secrets.dat` (API key and account token); legacy profiles migrate automatically.

---

## ❓ FAQ

- **Do I need an account?** No. Board analysis, play, and local puzzles work offline without an account; a cloud account adds hosted AI, online puzzles, and rating/mistake sync.
- **Do I need an API key?** Only for AI chat. Enter your own key under the side-rail gear menu → API settings..., or sign in to use the hosted tier.
- **Does it support Chess960?** Yes. Analysis and play both handle Chess960, including loading a start position by index and importing 960 PGNs.
- **Is my game uploaded?** Local engine analysis never leaves your machine. When you ask the AI questions, the game and engine data are sent to the model you configured; cloud features send only what they need to checkpause.com.
- **Why does Windows SmartScreen warn?** The build is unsigned: choose More info → Run anyway.

---

## 🙏 Credits

- Pieces come from Lichess open-source piece sets (cburnett, merida, chessnut, fantasy, spatial, celtic, kiwen-suwi, rhosgfx, totoy, mpchess), each owned by its author under GPLv2+ / Apache-2.0 / MIT / CC BY / CC0 licenses.
- Engine: [Stockfish](https://stockfishchess.org/) (GPLv3); the opening book is compiled from public opening lines. Puzzle data comes from the [Lichess puzzle database](https://database.lichess.org/) (CC0).
- Python libraries: openai (Apache-2.0), PySide6 (LGPL-3.0), numpy (BSD-3-Clause and bundled licenses), onnxruntime (MIT), cryptography (Apache-2.0 or BSD-3-Clause), python-dotenv (BSD-3-Clause). See [LICENSE](LICENSE) for the full third-party list.
- The Windows installer is built with [Inno Setup](https://jrsoftware.org/isinfo.php) and uses its official Simplified Chinese language file (`installer/languages/ChineseSimplified.isl`, maintained by Zhenghan Yang); the Linux build is packaged as `tar.gz` with PyInstaller.
- License: CheckPause is proprietary software — Copyright (C) 2026 CometZZZ, all rights reserved. See [LICENSE](LICENSE). Bundled components keep their own terms, including Stockfish (GPLv3, separate process) and the piece sets listed above.

---

## ⬇️ Download

**Latest: CheckPause v2.4.0 (Windows x64)**

- 🚀 **Global CDN (recommended)**: [CheckPause_Setup_2.4.0.zip](https://pub-d4ecc17f7295423188e5f8da52a4c89f.r2.dev/CheckPause_Setup_2.4.0.zip) — served from Cloudflare R2, usually much faster than the old mirror outside mainland China
- 📦 [Download from GitHub](https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause_Setup_2.4.0.zip) (123.7 MiB — ships with Stockfish, the opening book, piece assets, move sounds, and a curated Lichess puzzle set)
- SHA-256: `68E8204B0CF5102C5D8BDF9F412A5688A8DB11BDE2EF5413E20AD97EFCF69D07` (the zip; both links serve the identical file)
- **Extract the zip** to get `CheckPause_Setup_2.4.0.exe` (SHA-256 `58C43DA67BE9946080FC3239CDC1BE0BE6A9F81A588C3F73E068DD9DC463D1A3`), then run the installer and launch CheckPause from the desktop or Start Menu. The build is unsigned; if SmartScreen appears, choose More info → Run anyway.

**Latest: CheckPause v2.4.0 (Linux x64)**

- 🚀 **Global CDN (recommended)**: [CheckPause-2.4.0-linux-x64.tar.gz](https://pub-d4ecc17f7295423188e5f8da52a4c89f.r2.dev/CheckPause-2.4.0-linux-x64.tar.gz) — served from Cloudflare R2
- 📦 [Download from GitHub](https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause-2.4.0-linux-x64.tar.gz) (188.2 MiB — ships with Stockfish, the opening book, piece assets, move sounds, and a curated Lichess puzzle set)
- SHA-256: `1C2828CC6934B54473E70E0D59C1C6800A8724268FF23B105A6E7C4BA4F56CD4` (the tar.gz; both links serve the identical file)
- Extract the archive, then run `./CheckPause-2.4.0-linux-x64/CheckPause` (run `chmod +x CheckPause-2.4.0-linux-x64/CheckPause` first if needed). Requires a 64-bit desktop with glibc 2.35+ (Ubuntu 22.04 or newer) and X11 or Wayland.
- All releases: https://github.com/Comet-zzz/CheckPause/releases

---

[Chinese README](README.zh-CN.md) · [Russian README](README.ru.md)
