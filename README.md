<p align="center">
  <img src="assets/icons/app_icon.svg" width="96" alt="CheckPause">
</p>

<h1 align="center">CheckPause</h1>

<p align="center">
  CheckPause uses Stockfish for analysis, then lets any OpenAI-compatible LLM turn the data into natural-language explanations;<br>
  it also includes puzzles, lessons, and play.
</p>

<p align="center">
  <a href="https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause_Setup_2.4.0.zip"><img alt="Download for Windows" src="https://img.shields.io/badge/Download-Windows%20x64-0078D4?style=for-the-badge&logo=windows11&logoColor=white"></a>
  <a href="https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause-2.4.0-linux-x64.tar.gz"><img alt="Download for Linux" src="https://img.shields.io/badge/Download-Linux%20x64-FCC624?style=for-the-badge&logo=linux&logoColor=black"></a>
  <a href="https://checkpause.com"><img alt="Website" src="https://img.shields.io/badge/Website-checkpause.com-0891b2?style=for-the-badge&logo=googlechrome&logoColor=white"></a>
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: Proprietary" src="https://img.shields.io/badge/license-Proprietary-6b7280?style=flat-square"></a>
  <a href="README.zh-CN.md"><img alt="中文" src="https://img.shields.io/badge/%E4%B8%AD%E6%96%87-blue?style=flat-square"></a>
  <a href="README.md"><img alt="English" src="https://img.shields.io/badge/English-6b7280?style=flat-square"></a>
  <a href="README.ru.md"><img alt="Русский" src="https://img.shields.io/badge/%D0%A0%D1%83%D1%81%D1%81%D0%BA%D0%B8%D0%B9-red?style=flat-square"></a>
</p>

<p align="center"><sub>Local Stockfish analysis · OpenAI-compatible explanations · Chess960 · Windows / Linux</sub></p>

---

## ✨ Features

<table>
<tr>
<td width="54%" valign="middle">
<a href="docs/readme/en/analysis.png"><img src="docs/readme/en/analysis.png" width="100%" alt="Review workspace"></a>
</td>
<td width="46%" valign="middle">
<h3>♟️ Free analysis and ratings</h3>
<ul>
<li>Stockfish scores every ply in the background, with a live progress bar and a stop button; the bundled Polyglot opening book recognises book moves and skips the engine.</li>
<li>Grade every move — Brilliant, Great, Best, Excellent, Good, Book, Forced, Only move, Inaccuracy, Mistake, Miss, Blunder — and rate the whole game's accuracy.</li>
<li>The board, move list and result strip share one review workspace; the strip shows accuracy and per-grade counts; click a move or use the mouse wheel to browse.</li>
<li>Standard chess and Chess960 are both supported: load any of the 960 start positions by index.</li>
<li>Re-analyse at a chosen depth.</li>
</ul>
</td>
</tr>
</table>

<table>
<tr>
<td width="46%" valign="middle">
<h3>💬 Ask the LLM in plain language</h3>
<ul>
<li>Engine data is passed to the model as context, so answers stay grounded in the position and engine evaluation.</li>
<li>Ask about any move: "Wasn't 10.Nxb5 just losing a knight?"</li>
<li>Works with OpenAI, OpenRouter, and local models — anything that speaks the OpenAI API.</li>
</ul>
</td>
<td width="54%" valign="middle">
<a href="docs/readme/en/chat.png"><img src="docs/readme/en/chat.png" width="100%" alt="Asking the coach"></a>
</td>
</tr>
</table>

<table>
<tr>
<td width="54%" valign="middle">
<a href="docs/readme/en/puzzle.png"><img src="docs/readme/en/puzzle.png" width="100%" alt="Online puzzles"></a>
</td>
<td width="46%" valign="middle">
<h3>🧩 Train with puzzles</h3>
<ul>
<li>With a cloud account, use online puzzles; offline, use the curated sample or import your own Lichess CSV or FEN-based PGN collections.</li>
<li>Each puzzle shows its rating and themes.</li>
</ul>
</td>
</tr>
</table>

<table>
<tr>
<td width="46%" valign="middle">
<h3>📈 Puzzle records</h3>
<ul>
<li>A cloud account syncs your puzzle rating and mistakes; the Records page shows your online rating, practice history, and theme performance.</li>
</ul>
</td>
<td width="54%" valign="middle">
<a href="docs/readme/en/puzzle_records.png"><img src="docs/readme/en/puzzle_records.png" width="100%" alt="Puzzle records"></a>
</td>
</tr>
</table>

<table>
<tr>
<td width="54%" valign="middle">
<a href="docs/readme/en/play.png"><img src="docs/readme/en/play.png" width="100%" alt="Play panel"></a>
</td>
<td width="46%" valign="middle">
<h3>🎮 Play</h3>
<ul>
<li>A 100–3000 ELO slider; 1320 and above is calibrated by Stockfish's own Elo limiter, and below that Skill Level and a node budget approximate it.</li>
<li>Common time controls (1+0 through 30+0, with increments or unlimited); standard rules or Chess960.</li>
</ul>
</td>
</tr>
</table>

<table>
<tr>
<td width="46%" valign="middle">
<h3>📊 Records</h3>
<ul>
<li>A compact accuracy ring beside the player avatar sits above timeline cards of per-game accuracy.</li>
</ul>
</td>
<td width="54%" valign="middle">
<a href="docs/readme/en/stats.png"><img src="docs/readme/en/stats.png" width="100%" alt="Statistics page"></a>
</td>
</tr>
</table>

<table>
<tr>
<td width="50%" valign="top">
<h3>☁️ Optional cloud account</h3>
<p>Sign in to sync puzzle rating and mistakes and use the hosted AI tier.</p>
</td>
<td width="50%" valign="top">
<h3>🔒 Private by design</h3>
<p>Local engine analysis and your API key stay on your machine.</p>
</td>
</tr>
</table>

---

## 🚀 Quick Start

Requirements: Windows 10/11 (x64) or Linux (x64, glibc 2.35+ / Ubuntu 22.04 or newer). No Python needed — Stockfish, the opening book and all assets are bundled.

<table>
<tr>
<td width="46%" valign="middle">
<a href="docs/readme/en/welcome.png"><img src="docs/readme/en/welcome.png" width="100%" alt="First launch"></a>
</td>
<td width="54%" valign="middle">
<h3>👋 First launch</h3>
<ul>
<li>When the app opens, <b>sign in</b> to an existing cloud account, <b>register a new account</b>, or choose <b>offline mode</b> to start right away.</li>
<li>Board analysis, offline play and local puzzles work without an account; signing in syncs puzzle ratings and mistakes and unlocks the hosted AI.</li>
</ul>
</td>
</tr>
</table>

### Windows users

1. Get `CheckPause_Setup_2.4.0.zip` from the Download section at the end of this file, then extract it to get `CheckPause_Setup_2.4.0.exe`.
2. Run the installer and follow the prompts — no administrator rights needed, and a desktop shortcut is optional.
3. Launch CheckPause from the desktop or Start Menu; the first launch lets you sign in to a cloud account, create one, or continue offline.
4. Open the gear menu in the side rail → API settings... and fill in the API key, base URL and model name for an OpenAI-compatible endpoint (for example DeepSeek).
5. Open or paste a PGN in the Panel module, click Analyze, then review the move notes, accuracy and stats in the review workspace or open the chat sheet to ask the AI.

> Analysis and board features work without an API key; only AI chat needs one.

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
