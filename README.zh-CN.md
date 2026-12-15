<p align="center">
  <img src="assets/icons/app_icon.svg" width="96" alt="CheckPause">
</p>

<h1 align="center">CheckPause</h1>

<p align="center">
  CheckPause 使用 Stockfish 进行分析，再由任意 OpenAI 兼容的LLM把数据翻译成自然语言讲解；<br>
  同时提供免费的谜题、课程学习、对弈等功能。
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



---

## ✨ 功能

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

<table>
<tr>
<td width="50%" valign="top">
<h3>🪟 Windows 用户</h3>
<ol>
<li>从文末「下载」获取 <code>CheckPause_Setup_2.4.0.zip</code>，解压后得到 <code>CheckPause_Setup_2.4.0.exe</code>。</li>
<li>双击运行安装包，按提示完成安装（无需管理员权限，可勾选创建桌面快捷方式）。</li>
<li>从桌面或开始菜单启动 CheckPause；首次使用可选择登录/注册云端账号，或直接进入离线模式。</li>
</ol>
</td>
<td width="50%" valign="top">
<h3>🐧 Linux 用户</h3>
<ol>
<li>从文末「下载」获取 <code>CheckPause-2.4.0-linux-x64.tar.gz</code>，解压后进入目录。</li>
<li>运行 <code>./CheckPause-2.4.0-linux-x64/CheckPause</code>；如果可执行权限丢失，先执行 <code>chmod +x CheckPause-2.4.0-linux-x64/CheckPause</code>。</li>
<li>需要 64 位 Linux 桌面环境（glibc 2.35+，Ubuntu 22.04 及以上）和 X11 或 Wayland；Stockfish 与全部资源已内置。</li>
</ol>
</td>
</tr>
</table>



---

## ❓ 常见问题

<table>
<tr>
<td width="50%" valign="top">
<p><b>需要账号吗？</b><br>不需要。棋盘分析、离线对弈和本地谜题都能离线使用；云账号用于托管 AI、在线谜题以及分数/错题同步。</p>
</td>
<td width="50%" valign="top">
<p><b>需要 API Key 吗？</b><br>只有 AI 对话需要。在左侧栏齿轮菜单 →「API 设置...」里填自己的 Key，或登录使用托管线路。</p>
</td>
</tr>
</table>

<table>
<tr>
<td width="100%" valign="top">
<p><b>为什么 Windows 会弹安全警告？</b><br>安装包未签名：选「更多信息 → 仍要运行」即可。</p>
</td>
</tr>
</table>

---

## 🙏 致谢与许可

<details>
<summary>展开查看完整清单</summary>

- 棋子来自 Lichess 开源棋子集（cburnett、merida、chessnut、fantasy、spatial、celtic、kiwen-suwi、rhosgfx、totoy、mpchess），版权归各作者所有，遵循 GPLv2+ / Apache-2.0 / MIT / CC BY / CC0 等许可。
- 引擎为 [Stockfish](https://stockfishchess.org/)（GPLv3），开局库由公开开局线路编译；谜题数据来自 [Lichess puzzle database](https://database.lichess.org/)（CC0）。
- Python 依赖：openai（Apache-2.0）、PySide6（LGPL-3.0）、numpy（BSD-3-Clause 及随附许可）、onnxruntime（MIT）、cryptography（Apache-2.0 或 BSD-3-Clause）、python-dotenv（BSD-3-Clause）。完整第三方清单见 [LICENSE](LICENSE)。
- Windows 安装包由 [Inno Setup](https://jrsoftware.org/isinfo.php) 生成，并使用其官方简体中文语言包（`installer/languages/ChineseSimplified.isl`，维护者 Zhenghan Yang）；Linux 版使用 PyInstaller 打包为 `tar.gz`。
- 许可：CheckPause 为**专有软件**，版权所有 (C) 2026 CometZZZ，保留所有权利，详见 [LICENSE](LICENSE)。内置组件沿用各自原有许可——Stockfish 为 GPLv3（源码可从 https://stockfishchess.org/download/ 获取），棋子集遵循上述各自许可。

</details>

---

## ⬇️ 下载 · 最新版 v2.4.0

<table>
<tr>
<td width="50%" valign="top">
<h3>🪟 Windows x64</h3>
<p><sub>推荐使用 R2 全球 CDN，下载速度更快</sub></p>
<p><a href="https://pub-d4ecc17f7295423188e5f8da52a4c89f.r2.dev/CheckPause_Setup_2.4.0.zip"><img alt="R2 CDN 下载 Windows（推荐）" src="https://img.shields.io/badge/R2%20CDN-Download%20Windows%20x64-F38020?style=for-the-badge&logo=cloudflare&logoColor=white"></a></p>
<p>📦 <a href="https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause_Setup_2.4.0.zip">GitHub 下载</a></p>
<p>解压得到 <code>CheckPause_Setup_2.4.0.exe</code>，双击运行安装包即可，安装后从桌面或开始菜单启动；程序未签名，若 Windows SmartScreen 提示，请选择「更多信息 → 仍要运行」。</p>
</td>
<td width="50%" valign="top">
<h3>🐧 Linux x64</h3>
<p><sub>推荐使用 R2 全球 CDN，下载速度更快</sub></p>
<p><a href="https://pub-d4ecc17f7295423188e5f8da52a4c89f.r2.dev/CheckPause-2.4.0-linux-x64.tar.gz"><img alt="R2 CDN 下载 Linux（推荐）" src="https://img.shields.io/badge/R2%20CDN-Download%20Linux%20x64-F38020?style=for-the-badge&logo=cloudflare&logoColor=white"></a></p>
<p>📦 <a href="https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause-2.4.0-linux-x64.tar.gz">GitHub 下载</a></p>
<p>解压后运行 <code>./CheckPause-2.4.0-linux-x64/CheckPause</code>（如无执行权限先 <code>chmod +x CheckPause-2.4.0-linux-x64/CheckPause</code>）；需要 64 位 Linux 桌面（glibc 2.35+，Ubuntu 22.04 及以上）和 X11 / Wayland。</p>
</td>
</tr>
</table>



<p align="center">全部版本：https://github.com/Comet-zzz/CheckPause/releases</p>

---

[English README](README.md) · [Russian README](README.ru.md)
