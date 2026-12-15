<p align="center">
  <img src="assets/icons/app_icon.svg" width="96" alt="CheckPause">
</p>

<h1 align="center">CheckPause</h1>

<p align="center">
  CheckPause 使用 Stockfish 进行分析，再由任意 OpenAI 兼容的LLM把数据翻译成自然语言讲解；<br>
  同时提供谜题、课程学习、对弈等功能。
</p>

<p align="center">
  <a href="https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause_Setup_2.4.0.zip"><img alt="下载 Windows 版" src="https://img.shields.io/badge/Download-Windows%20x64-0078D4?style=for-the-badge&logo=windows11&logoColor=white"></a>
  <a href="https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause-2.4.0-linux-x64.tar.gz"><img alt="下载 Linux 版" src="https://img.shields.io/badge/Download-Linux%20x64-FCC624?style=for-the-badge&logo=linux&logoColor=black"></a>
  <a href="https://checkpause.com"><img alt="官网" src="https://img.shields.io/badge/Website-checkpause.com-0891b2?style=for-the-badge&logo=googlechrome&logoColor=white"></a>
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: Proprietary" src="https://img.shields.io/badge/license-Proprietary-6b7280?style=flat-square"></a>
  <a href="README.zh-CN.md"><img alt="中文" src="https://img.shields.io/badge/%E4%B8%AD%E6%96%87-blue?style=flat-square"></a>
  <a href="README.md"><img alt="English" src="https://img.shields.io/badge/English-6b7280?style=flat-square"></a>
  <a href="README.ru.md"><img alt="Русский" src="https://img.shields.io/badge/%D0%A0%D1%83%D1%81%D1%81%D0%BA%D0%B8%D0%B9-red?style=flat-square"></a>
</p>

<p align="center"><sub>Stockfish 本地分析 · OpenAI 兼容讲解 · Chess960 · Windows / Linux</sub></p>

---

## ✨ 功能特性

<table>
<tr>
<td width="54%" valign="middle">
<a href="docs/readme/zh/analysis.png"><img src="docs/readme/zh/analysis.png" width="100%" alt="复盘工作区"></a>
</td>
<td width="46%" valign="middle">
<h3>♟️ 免费分析与评级</h3>
<ul>
<li>Stockfish 在后台逐步评分，进度条实时显示、可随时停止；内置 Polyglot 开局谱库会自动识别谱着并跳过引擎计算。</li>
<li>对每一步给出评级——精妙、绝佳、最佳、优秀、良好、谱着、被迫、唯一着、不精确、失误、漏着、严重失误——并计算整盘准确度。</li>
<li>棋盘、着法列表和结果栏整合在同一个复盘工作区；结果栏展示准确度与各评级数量；点击着法或滚轮即可浏览棋谱。</li>
<li>支持标准国际象棋与 Chess960：可按编号载入任意 960 起始局面。</li>
<li>可以按深度重新分析。</li>
</ul>
</td>
</tr>
</table>

<table>
<tr>
<td width="46%" valign="middle">
<h3>💬 让LLM用自然语言讲解</h3>
<ul>
<li>引擎数据会作为上下文交给大模型，讲解紧扣局面与引擎评估。</li>
<li>可以对任意一步提问：「10.Nxb5 不是白丢一个马吗？」</li>
<li>兼容 OpenAI、OpenRouter 及本地模型，只要支持 OpenAI 接口即可。</li>
</ul>
</td>
<td width="54%" valign="middle">
<a href="docs/readme/zh/chat.png"><img src="docs/readme/zh/chat.png" width="100%" alt="向教练提问"></a>
</td>
</tr>
</table>

<table>
<tr>
<td width="54%" valign="middle">
<a href="docs/readme/zh/puzzle.png"><img src="docs/readme/zh/puzzle.png" width="100%" alt="在线谜题"></a>
</td>
<td width="46%" valign="middle">
<h3>🧩 谜题训练</h3>
<ul>
<li>登录云账号后可使用在线谜题功能；离线可使用内置精选样例，或导入 Lichess CSV / 含 FEN 的 PGN 题集。</li>
<li>每题显示难度与主题。</li>
</ul>
</td>
</tr>
</table>

<table>
<tr>
<td width="46%" valign="middle">
<h3>📈 谜题记录</h3>
<ul>
<li>云账号会同步谜题评分与错题；「记录」页展示在线评分、练习统计与主题表现。</li>
</ul>
</td>
<td width="54%" valign="middle">
<a href="docs/readme/zh/puzzle_records.png"><img src="docs/readme/zh/puzzle_records.png" width="100%" alt="谜题记录"></a>
</td>
</tr>
</table>

<table>
<tr>
<td width="54%" valign="middle">
<a href="docs/readme/zh/play.png"><img src="docs/readme/zh/play.png" width="100%" alt="对弈面板"></a>
</td>
<td width="46%" valign="middle">
<h3>🎮 对弈</h3>
<ul>
<li>100–3000 分 ELO 难度滑条；1320 分以上由引擎自带的 Elo 限制器标定，更低分数用技能等级加节点预算来近似。</li>
<li>常用计时模式（1+0 到 30+0，含加秒与无限制）；支持标准规则和 Chess960。</li>
</ul>
</td>
</tr>
</table>

<table>
<tr>
<td width="46%" valign="middle">
<h3>📊 记录</h3>
<ul>
<li>顶部显示玩家头像与紧凑的准确度环，下方用时间线卡片展示逐盘准确度。</li>
</ul>
</td>
<td width="54%" valign="middle">
<a href="docs/readme/zh/stats.png"><img src="docs/readme/zh/stats.png" width="100%" alt="统计页"></a>
</td>
</tr>
</table>

<table>
<tr>
<td width="50%" valign="top">
<h3>☁️ 可选云账号</h3>
<p>登录后可同步谜题评分与错题、使用托管 AI 线路。</p>
</td>
<td width="50%" valign="top">
<h3>🔒 隐私优先</h3>
<p>本地引擎分析和 API Key 只留在本机。</p>
</td>
</tr>
</table>

---

## 🚀 快速开始

系统要求：Windows 10/11（x64）或 Linux（x64，glibc 2.35+ / Ubuntu 22.04 及以上）。无需安装 Python——Stockfish、开局库与全部资源均已内置。

<table>
<tr>
<td width="46%" valign="middle">
<a href="docs/readme/zh/welcome.png"><img src="docs/readme/zh/welcome.png" width="100%" alt="首次启动"></a>
</td>
<td width="54%" valign="middle">
<h3>👋 首次启动</h3>
<ul>
<li>打开后可以直接<b>登录</b>已有云账号、<b>注册新账号</b>，或选择<b>使用离线模式</b>立即开始。</li>
<li>离线也能使用棋盘分析、离线对弈和本地谜题；登录后可同步谜题评分与错题，并使用托管 AI。</li>
</ul>
</td>
</tr>
</table>

### Windows 用户

1. 从文末「下载」获取 `CheckPause_Setup_2.4.0.zip`，解压后得到 `CheckPause_Setup_2.4.0.exe`；
2. 双击运行安装包，按提示完成安装（无需管理员权限，可勾选创建桌面快捷方式）；
3. 从桌面或开始菜单启动 CheckPause，首次使用可选择登录/注册云端账号，或直接进入离线模式；
4. 打开左侧栏齿轮菜单 →「API 设置...」，填写任意 OpenAI 兼容接口的 API Key、接口地址与模型名称（例如 DeepSeek）；
5. 在「面板」打开或粘贴 PGN，点击「开始分析」，完成后在复盘工作区查看逐手评语、准确度与统计，或打开讲解侧边栏向 AI 提问。

> 没有配置 API 也能正常分析和看棋，只是 AI 对话不可用。

### Linux 用户

1. 从文末「下载」获取 `CheckPause-2.4.0-linux-x64.tar.gz`，解压后进入目录；
2. 运行 `./CheckPause-2.4.0-linux-x64/CheckPause`；如果可执行权限丢失，先执行 `chmod +x CheckPause-2.4.0-linux-x64/CheckPause`；
3. 需要 64 位 Linux 桌面环境（glibc 2.35+，Ubuntu 22.04 及以上）和 X11 或 Wayland；Stockfish 与全部资源已内置。

---

## ⚙️ 配置与数据

- 左侧栏齿轮菜单 →「API 设置...」是自带 Key 的本地路径：填写任意 OpenAI 兼容服务的 API Key、接口地址与模型名称；登录云端账号则切换到托管线路。
- 用户数据在 Windows 位于 `%APPDATA%\CheckPause\`，在 Linux 位于 `~/.checkpause/`，内含 `profile.json`（用户名、语言、主题、外观、历史记录）、`settings.json`（非敏感设置）与 `secrets.dat`（API Key 和账号令牌），旧版一并迁移。

---

## ❓ 常见问题

- **需要账号吗？** 不需要。棋盘分析、离线对弈和本地谜题都能离线使用；云账号用于托管 AI、在线谜题以及分数/错题同步。
- **需要 API Key 吗？** 只有 AI 对话需要。在左侧栏齿轮菜单 →「API 设置...」里填自己的 Key，或登录使用托管线路。
- **支持 Chess960 吗？** 支持。复盘和对弈都能处理 Chess960，可按编号载入起始局面，也能导入 960 棋谱。
- **棋谱会上传吗？** 本地引擎分析完全在本机进行；向 AI 提问时，棋谱与引擎数据会发送给你所配置的模型；云功能只会把对应所需的数据发送到 checkpause.com。
- **为什么 Windows 会弹安全警告？** 安装包未签名：选「更多信息 → 仍要运行」即可。

---

## 🙏 致谢

- 棋子来自 Lichess 开源棋子集（cburnett、merida、chessnut、fantasy、spatial、celtic、kiwen-suwi、rhosgfx、totoy、mpchess），版权归各作者所有，遵循 GPLv2+ / Apache-2.0 / MIT / CC BY / CC0 等许可。
- 引擎为 [Stockfish](https://stockfishchess.org/)（GPLv3），开局库由公开开局线路编译；谜题数据来自 [Lichess puzzle database](https://database.lichess.org/)（CC0）。
- Python 依赖：openai（Apache-2.0）、PySide6（LGPL-3.0）、numpy（BSD-3-Clause 及随附许可）、onnxruntime（MIT）、cryptography（Apache-2.0 或 BSD-3-Clause）、python-dotenv（BSD-3-Clause）。完整第三方清单见 [LICENSE](LICENSE)。
- Windows 安装包由 [Inno Setup](https://jrsoftware.org/isinfo.php) 生成，并使用其官方简体中文语言包（`installer/languages/ChineseSimplified.isl`，维护者 Zhenghan Yang）；Linux 版使用 PyInstaller 打包为 `tar.gz`。
- 许可：CheckPause 为**专有软件**，版权所有 (C) 2026 CometZZZ，保留所有权利，详见 [LICENSE](LICENSE)。内置组件沿用各自原有许可——Stockfish 为 GPLv3（源码可从 https://stockfishchess.org/download/ 获取），棋子集遵循上述各自许可。

---

## ⬇️ 下载

**最新版：CheckPause v2.4.0（Windows x64）**

- 🚀 **全球 CDN（推荐）**：[CheckPause_Setup_2.4.0.zip](https://pub-d4ecc17f7295423188e5f8da52a4c89f.r2.dev/CheckPause_Setup_2.4.0.zip) — 托管在 Cloudflare R2，海外和代理网络通常比旧镜像快很多
- 📦 [GitHub 下载](https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause_Setup_2.4.0.zip)（123.7 MiB，已内置 Stockfish、开局库、棋子资源、走棋音效与 Lichess 精选题集）
- SHA-256：`68E8204B0CF5102C5D8BDF9F412A5688A8DB11BDE2EF5413E20AD97EFCF69D07`（压缩包；两个链接是同一个文件，哈希一致）
- **解压压缩包**，得到 `CheckPause_Setup_2.4.0.exe`（其 SHA-256 为 `58C43DA67BE9946080FC3239CDC1BE0BE6A9F81A588C3F73E068DD9DC463D1A3`），双击运行安装包即可，安装后从桌面或开始菜单启动；程序未签名，若 Windows SmartScreen 提示，请选择「更多信息 → 仍要运行」。

**最新版：CheckPause v2.4.0（Linux x64）**

- 🚀 **全球 CDN（推荐）**：[CheckPause-2.4.0-linux-x64.tar.gz](https://pub-d4ecc17f7295423188e5f8da52a4c89f.r2.dev/CheckPause-2.4.0-linux-x64.tar.gz) — 托管在 Cloudflare R2
- 📦 [GitHub 下载](https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause-2.4.0-linux-x64.tar.gz)（188.2 MiB，已内置 Stockfish、开局库、棋子资源、走棋音效与 Lichess 精选题集）
- SHA-256：`1C2828CC6934B54473E70E0D59C1C6800A8724268FF23B105A6E7C4BA4F56CD4`（tar.gz；两个链接是同一个文件，哈希一致）
- 解压后运行 `./CheckPause-2.4.0-linux-x64/CheckPause`（如无执行权限先 `chmod +x CheckPause-2.4.0-linux-x64/CheckPause`）；需要 64 位 Linux 桌面（glibc 2.35+，Ubuntu 22.04 及以上）和 X11 / Wayland。
- 全部版本：https://github.com/Comet-zzz/CheckPause/releases

---

[English README](README.md) · [Russian README](README.ru.md)
