# ♟️ CheckPause


<a href="https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause_Setup_2.4.0.zip"><img alt="Windows x64" src="https://img.shields.io/badge/Windows-x64-0078D4?style=for-the-badge&logo=data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPHBhdGggZmlsbD0iI2ZmZiIgZD0iTTAgMGgxMS40djExLjRIMHptMTIuNiAwSDI0djExLjRIMTIuNnpNMCAxMi42aDExLjRWMjRIMHptMTIuNiAwSDI0VjI0SDEyLjZ6Ii8%2BPC9zdmc%2B"></a>
<a href="https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause-2.4.0-linux-x64.tar.gz"><img alt="Linux x64" src="https://img.shields.io/badge/Linux-x64-FCC624?style=for-the-badge&logo=linux&logoColor=black"></a>
[![license](https://img.shields.io/badge/license-Proprietary-lightgrey?style=for-the-badge)](LICENSE)
[![中文](https://img.shields.io/badge/%E4%B8%AD%E6%96%87-blue?style=for-the-badge)](README.zh-CN.md)
[![English](https://img.shields.io/badge/English-gray?style=for-the-badge)](README.md)
[![Русский](https://img.shields.io/badge/%D0%A0%D1%83%D1%81%D1%81%D0%BA%D0%B8%D0%B9-red?style=for-the-badge)](README.ru.md)

CheckPause 使用 Stockfish 进行分析，再由任意 OpenAI 兼容的大模型把引擎数据翻译成自然语言讲解；同时提供谜题、课程学习、对弈等功能。

![CheckPause 复盘界面：棋盘上的推荐着法箭头、着法列表里的逐手评语与准确度总结](docs/readme/zh/analysis.png)

---

## ✨ 功能特性

### ♟️ 免费分析与逐手评级

![复盘工作区：棋盘推荐箭头、逐手评语与右侧结果栏](docs/readme/zh/analysis.png)

- Stockfish 在后台逐步评分，进度条实时显示、可随时停止；内置 Polyglot 开局谱库会自动识别谱着并跳过引擎计算。
- 对每一步给出评级——精妙、绝佳、最佳、优秀、良好、谱着、被迫、唯一着、不精确、失误、漏着、严重失误——并计算整盘准确度。
- 棋盘、着法列表和结果栏整合在同一个复盘工作区；结果栏展示准确度与各评级数量，可筛选白方/黑方，点击着法或滚轮即可浏览棋谱。
- 支持标准国际象棋与 Chess960：可按编号载入任意 960 起始局面；导入 960 棋谱时会自动回显其编号。
- 可以按深度重新分析；统计与 AI 讲解通过侧边面板打开，不打断复盘。

### 💬 让大模型用自然语言讲解

![向教练提问：为什么弃马之后白棋依然占优](docs/readme/zh/chat.png)

- 引擎数据会作为上下文交给大模型，讲解紧扣局面与引擎评估。
- 可以对任意一步提问：「10.Nxb5 不是白丢一个马吗？」
- 兼容 OpenAI、OpenRouter 及本地模型，只要支持 OpenAI 接口即可。

### 🧩 谜题训练

![在线谜题：评分、每日一题与挑战模式](docs/readme/zh/puzzle.png)

- 登录云账号后可使用在线谜题功能；离线可使用内置精选样例，或导入 Lichess CSV / 含 FEN 的 PGN 题集。
- 走对继续、走错提示，对手自动应着；支持提示箭头与重试，每题显示难度与主题。
- 云账号会同步谜题评分与错题；「记录」页展示在线评分、练习统计与主题表现。

![谜题记录：在线评分、练习统计与主题表现](docs/readme/zh/puzzle_records.png)

### 🎮 对弈

![对弈面板：立体棋钟与精简后的设置面板](docs/readme/zh/play.png)

- 100–3000 分 ELO 难度滑条；1320 分以上由引擎自带的 Elo 限制器标定，更低分数用技能等级加节点预算来近似。
- 常用计时模式（1+0 到 30+0，含加秒与无限制），可执白或执黑，可选开局与残局；支持标准规则和 Chess960。
- 对局区分为对手信息、对局状态和操作按钮三部分，双方配有立体棋钟；对局中操作精简为图标按钮，支持求和、悔棋、认输。
- 对局结束后可一键「再来一局」或送入分析；对局开始时提前加载 Stockfish，白方未走子前会禁用翻转棋盘。

### 🎓 入门课程

- 棋盘配侧栏的分步互动课程，按主题分组；每一步先讲思路，再让用户走出正确着法。
- 课程进度保存在本机，下次可以继续学习。

### 📈 记录

![统计页：顶部准确度环与时间线记录](docs/readme/zh/stats.png)

- 顶部显示玩家头像与紧凑的准确度环，下方用时间线卡片展示逐盘准确度。
- 支持多选记录并批量删除，历史表现一目了然。

### ☁️ 可选云账号

- 登录后可同步谜题评分与错题、使用托管 AI 线路；账号信息与充值入口整合在账号对话框中，充值区可折叠。

### 🔒 隐私优先

- 本地引擎分析和 API Key 只留在本机；托管 AI、在线谜题、账号同步等功能只会把对应所需的数据发送到 checkpause.com。

---

## 🚀 快速开始

系统要求：Windows 10/11（x64）或 Linux（x64，glibc 2.35+ / Ubuntu 22.04 及以上）。无需安装 Python——Stockfish、开局库与全部资源均已内置。

### Windows 用户

1. 从文末「下载」获取 `CheckPause_Setup_2.4.0.zip`，解压后得到 `CheckPause_Setup_2.4.0.exe`；
2. 双击运行安装包，按提示完成安装（无需管理员权限，可勾选创建桌面快捷方式）；
3. 从桌面或开始菜单启动 CheckPause，首次使用可选择登录/注册云端账号，或直接进入离线模式；
4. 打开左侧栏齿轮菜单 →「API 设置...」，填写任意 OpenAI 兼容接口的 API Key、接口地址与模型名称（例如 DeepSeek）；
5. 在「面板」打开或粘贴 PGN，点击「开始分析」，完成后在复盘工作区查看逐手评语、准确度与统计，或打开讲解侧边栏向 AI 提问。

> 没有配置 API 也能正常分析和看棋，只是 AI 对话不可用。

![首次启动：登录/注册云端账号，或直接进入离线模式](docs/readme/zh/welcome.png)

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
