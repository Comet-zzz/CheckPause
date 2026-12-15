<p align="center">
  <img src="assets/icons/app_icon.svg" width="96" alt="CheckPause">
</p>

<h1 align="center">CheckPause</h1>

<p align="center">
  CheckPause использует Stockfish для анализа, а затем позволяет любой OpenAI-совместимой LLM переводить данные движка в объяснения на естественном языке;<br>
  также есть бесплатные задачи, уроки и игра.
</p>

<p align="center">
  <a href="https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause_Setup_2.4.0.zip"><img alt="Скачать для Windows" src="https://img.shields.io/badge/Download-Windows%20x64-0078D4?style=for-the-badge&logo=windows11&logoColor=white"></a>
  <a href="https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause-2.4.0-linux-x64.tar.gz"><img alt="Скачать для Linux" src="https://img.shields.io/badge/Download-Linux%20x64-FCC624?style=for-the-badge&logo=linux&logoColor=black"></a>
  <a href="https://checkpause.com"><img alt="Сайт" src="https://img.shields.io/badge/Website-checkpause.com-0891b2?style=for-the-badge&logo=googlechrome&logoColor=white"></a>
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: Proprietary" src="https://img.shields.io/badge/license-Proprietary-6b7280?style=flat-square"></a>
  <a href="README.zh-CN.md"><img alt="中文" src="https://img.shields.io/badge/%E4%B8%AD%E6%96%87-blue?style=flat-square"></a>
  <a href="README.md"><img alt="English" src="https://img.shields.io/badge/English-6b7280?style=flat-square"></a>
  <a href="README.ru.md"><img alt="Русский" src="https://img.shields.io/badge/%D0%A0%D1%83%D1%81%D1%81%D0%BA%D0%B8%D0%B9-red?style=flat-square"></a>
</p>

---

## ✨ Возможности

<table>
<tr>
<td width="54%" valign="middle">
<a href="docs/readme/en/analysis.png"><img src="docs/readme/en/analysis.png" width="100%" alt="Рабочая область разбора"></a>
</td>
<td width="46%" valign="middle">
<h3>♟️ Бесплатный анализ и оценки</h3>
<ul>
<li>Stockfish оценивает каждый полуход в фоне, с индикатором прогресса и кнопкой остановки; встроенная книга Polyglot распознаёт теоретические ходы и пропускает расчёт движка.</li>
<li>Каждый ход получает оценку — Блестящий, Отличный, Лучший, Превосходный, Хороший, Теоретический, Вынужденный, Единственный ход, Неточность, Ошибка, Зевок, Грубая ошибка — а затем всей партии выставляется рейтинг точности.</li>
<li>Доска, список ходов и панель результата объединены в одной рабочей области; панель показывает точность и количество оценок; ходы можно листать кликом или колесом мыши.</li>
<li>Поддерживаются обычные шахматы и Chess960: можно загрузить любую из 960 начальных позиций по номеру.</li>
<li>Можно перезапустить анализ с выбранной глубиной.</li>
</ul>
</td>
</tr>
</table>

<table>
<tr>
<td width="46%" valign="middle">
<h3>💬 Пусть LLM объясняет простым языком</h3>
<ul>
<li>Данные движка передаются модели как контекст, поэтому ответы опираются на позицию и оценку движка.</li>
<li>Спрашивайте о любом ходе: «Разве 10.Nxb5 не просто теряет коня?»</li>
<li>Работает с OpenAI, OpenRouter и локальными моделями — всем, что поддерживает OpenAI API.</li>
</ul>
</td>
<td width="54%" valign="middle">
<a href="docs/readme/en/chat.png"><img src="docs/readme/en/chat.png" width="100%" alt="Вопрос тренеру"></a>
</td>
</tr>
</table>

<table>
<tr>
<td width="54%" valign="middle">
<a href="docs/readme/en/puzzle.png"><img src="docs/readme/en/puzzle.png" width="100%" alt="Онлайн-задачи"></a>
</td>
<td width="46%" valign="middle">
<h3>🧩 Тренировка на задачах</h3>
<ul>
<li>С облачным аккаунтом доступны онлайн-задачи; офлайн можно использовать встроенную подборку или импортировать свои наборы Lichess CSV или PGN с FEN.</li>
<li>Для каждой задачи показываются рейтинг и темы.</li>
</ul>
</td>
</tr>
</table>

<table>
<tr>
<td width="46%" valign="middle">
<h3>📈 Записи задач</h3>
<ul>
<li>Облачный аккаунт синхронизирует рейтинг задач и ошибки; страница «Записи» показывает онлайн-рейтинг, историю тренировок и результаты по темам.</li>
</ul>
</td>
<td width="54%" valign="middle">
<a href="docs/readme/en/puzzle_records.png"><img src="docs/readme/en/puzzle_records.png" width="100%" alt="Записи задач"></a>
</td>
</tr>
</table>

<table>
<tr>
<td width="54%" valign="middle">
<a href="docs/readme/en/play.png"><img src="docs/readme/en/play.png" width="100%" alt="Панель игры"></a>
</td>
<td width="46%" valign="middle">
<h3>🎮 Игра</h3>
<ul>
<li>Ползунок сложности 100–3000 ELO; выше 1320 используется ограничитель Elo самого Stockfish, а ниже — приближение через Skill Level и лимит узлов.</li>
<li>Популярные контроли времени (от 1+0 до 30+0, с добавлением времени или без лимита); обычные правила или Chess960.</li>
</ul>
</td>
</tr>
</table>

<table>
<tr>
<td width="46%" valign="middle">
<h3>📊 Записи</h3>
<ul>
<li>Компактное кольцо точности рядом с аватаром расположено над карточками результатов на таймлайне.</li>
</ul>
</td>
<td width="54%" valign="middle">
<a href="docs/readme/en/stats.png"><img src="docs/readme/en/stats.png" width="100%" alt="Страница статистики"></a>
</td>
</tr>
</table>

<table>
<tr>
<td width="50%" valign="top">
<h3>☁️ Необязательный облачный аккаунт</h3>
<p>Вход синхронизирует рейтинг задач и ошибки и открывает облачный AI.</p>
</td>
<td width="50%" valign="top">
<h3>🔒 Приватность по умолчанию</h3>
<p>Локальный анализ движка и ваш API-ключ остаются на вашем компьютере.</p>
</td>
</tr>
</table>

---

## 🚀 Быстрый старт

Требования: Windows 10/11 (x64) или Linux (x64, glibc 2.35+ / Ubuntu 22.04 или новее). Python не нужен — Stockfish, дебютная книга и все ресурсы уже встроены.

<table>
<tr>
<td width="46%" valign="middle">
<a href="docs/readme/en/welcome.png"><img src="docs/readme/en/welcome.png" width="100%" alt="Первый запуск"></a>
</td>
<td width="54%" valign="middle">
<h3>👋 Первый запуск</h3>
<ul>
<li>После запуска можно <b>войти</b> в существующий облачный аккаунт, <b>зарегистрировать новый</b> или выбрать <b>офлайн-режим</b> и начать сразу.</li>
<li>Анализ доски, офлайн-игра и локальные задачи работают без аккаунта; вход синхронизирует рейтинг задач и ошибки и открывает облачный AI.</li>
</ul>
</td>
</tr>
</table>

<table>
<tr>
<td width="50%" valign="top">
<h3>🪟 Пользователям Windows</h3>
<ol>
<li>Скачайте <code>CheckPause_Setup_2.4.0.zip</code> из раздела «Скачать» в конце этого файла и распакуйте его, чтобы получить <code>CheckPause_Setup_2.4.0.exe</code>.</li>
<li>Запустите установщик и следуйте подсказкам — права администратора не нужны, ярлык на рабочем столе создаётся по желанию.</li>
<li>Запустите CheckPause с рабочего стола или из меню «Пуск»; при первом запуске можно войти в облачный аккаунт, создать его или продолжить офлайн.</li>
</ol>
</td>
<td width="50%" valign="top">
<h3>🐧 Пользователям Linux</h3>
<ol>
<li>Скачайте <code>CheckPause-2.4.0-linux-x64.tar.gz</code> из раздела «Скачать» в конце этого файла и распакуйте архив.</li>
<li>Запустите <code>./CheckPause-2.4.0-linux-x64/CheckPause</code>; если потерялся бит исполнения, сначала выполните <code>chmod +x CheckPause-2.4.0-linux-x64/CheckPause</code>.</li>
<li>Требуется 64-битный Linux-десктоп с glibc 2.35+ (Ubuntu 22.04 или новее) и X11 или Wayland. Stockfish и все ресурсы уже встроены.</li>
</ol>
</td>
</tr>
</table>

---

## ❓ Частые вопросы

<table>
<tr>
<td width="50%" valign="top">
<p><b>Нужен ли аккаунт?</b><br>Нет. Анализ доски, игра и локальные задачи работают офлайн без аккаунта; облачный аккаунт добавляет облачный AI, онлайн-задачи и синхронизацию рейтинга/ошибок.</p>
</td>
<td width="50%" valign="top">
<p><b>Нужен ли API-ключ?</b><br>Только для AI-чата. Укажите свой ключ в меню шестерёнки → «Настройки API...» или войдите, чтобы использовать облачный тариф.</p>
</td>
</tr>
</table>

<table>
<tr>
<td width="100%" valign="top">
<p><b>Почему Windows SmartScreen предупреждает?</b><br>Сборка не подписана: выберите «Подробнее → Выполнить в любом случае».</p>
</td>
</tr>
</table>

---

## 🙏 Благодарности и лицензия

<details>
<summary>Показать полный список</summary>

- Фигуры взяты из открытых наборов Lichess (cburnett, merida, chessnut, fantasy, spatial, celtic, kiwen-suwi, rhosgfx, totoy, mpchess), каждый принадлежит своему автору и распространяется по лицензиям GPLv2+ / Apache-2.0 / MIT / CC BY / CC0.
- Движок: [Stockfish](https://stockfishchess.org/) (GPLv3); дебютная книга собрана из публичных дебютных линий. Данные задач — из [базы задач Lichess](https://database.lichess.org/) (CC0).
- Python-библиотеки: openai (Apache-2.0), PySide6 (LGPL-3.0), numpy (BSD-3-Clause и встроенные лицензии), onnxruntime (MIT), cryptography (Apache-2.0 или BSD-3-Clause), python-dotenv (BSD-3-Clause). Полный список третьих сторон — в [LICENSE](LICENSE).
- Установщик для Windows собран с помощью [Inno Setup](https://jrsoftware.org/isinfo.php) и использует его официальный файл упрощённого китайского языка (`installer/languages/ChineseSimplified.isl`, сопровождает Zhenghan Yang); Linux-версия упакована в `tar.gz` через PyInstaller.
- Лицензия: CheckPause — проприетарное ПО, Copyright (C) 2026 CometZZZ, все права защищены. См. [LICENSE](LICENSE). Встроенные компоненты сохраняют свои условия, включая Stockfish (GPLv3, отдельный процесс) и перечисленные выше наборы фигур.

</details>

---

## ⬇️ Скачать · Последняя версия v2.4.0

<table>
<tr>
<td width="50%" valign="top">
<h3>🪟 Windows x64</h3>
<p><sub>Рекомендуем скачивать через глобальный CDN R2 — это быстрее</sub></p>
<p><a href="https://pub-d4ecc17f7295423188e5f8da52a4c89f.r2.dev/CheckPause_Setup_2.4.0.zip"><img alt="R2 CDN: скачать для Windows (рекомендуется)" src="https://img.shields.io/badge/R2%20CDN-Download%20Windows%20x64-F38020?style=for-the-badge&logo=cloudflare&logoColor=white"></a></p>
<p>📦 <a href="https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause_Setup_2.4.0.zip">Скачать с GitHub</a></p>
<p>Распакуйте архив, чтобы получить <code>CheckPause_Setup_2.4.0.exe</code>, затем запустите установщик и откройте CheckPause с рабочего стола или из меню «Пуск». Сборка не подписана; если появится SmartScreen, выберите «Подробнее → Выполнить в любом случае».</p>
</td>
<td width="50%" valign="top">
<h3>🐧 Linux x64</h3>
<p><sub>Рекомендуем скачивать через глобальный CDN R2 — это быстрее</sub></p>
<p><a href="https://pub-d4ecc17f7295423188e5f8da52a4c89f.r2.dev/CheckPause-2.4.0-linux-x64.tar.gz"><img alt="R2 CDN: скачать для Linux (рекомендуется)" src="https://img.shields.io/badge/R2%20CDN-Download%20Linux%20x64-F38020?style=for-the-badge&logo=cloudflare&logoColor=white"></a></p>
<p>📦 <a href="https://github.com/Comet-zzz/CheckPause/releases/download/v2.4.0/CheckPause-2.4.0-linux-x64.tar.gz">Скачать с GitHub</a></p>
<p>Распакуйте архив и запустите <code>./CheckPause-2.4.0-linux-x64/CheckPause</code> (если нужно, сначала <code>chmod +x CheckPause-2.4.0-linux-x64/CheckPause</code>). Требуется 64-битный Linux-десктоп с glibc 2.35+ (Ubuntu 22.04 или новее) и X11 или Wayland.</p>
</td>
</tr>
</table>

<p align="center">Все релизы: https://github.com/Comet-zzz/CheckPause/releases</p>

---

[English README](README.md) · [Chinese README](README.zh-CN.md)
