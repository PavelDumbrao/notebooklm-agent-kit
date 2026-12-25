---
name: notebooklm-cli
description: "Полная работа с Google NotebookLM через CLI и MCP (notebooklm-py 0.8.7): установка, вход, анти-unsupported, источники, ask с цитатами, 5 персон, артефакты Studio и грабли."
---
# NotebookLM через CLI и MCP (`notebooklm-py 0.8.7`)

Google NotebookLM — grounded-ассистент Google: загружаешь источники в блокнот, он отвечает строго по ним с цитатами `[1]`, `[2]` и генерирует артефакты (аудио-подкаст, видео, слайды, квиз, карточки, инфографику, mind-map, таблицы). Управляется через пакет [`teng-lin/notebooklm-py`](https://github.com/teng-lin/notebooklm-py).

**Важно про `ask`:** внутри NotebookLM отвечает Gemini от Google, который **зеркалит источники**. Если спросить «кто ты» в блокноте из документации другой нейросети, он перескажет её как «я модель X». Факты с цитатами `[N]` надёжны, а утверждения про реальное поведение кода всегда сверяй с кодом.

---

## 0. Установка и диагностика `unsupported`

### Изолированная установка (`uv tool`)
```bash
uv tool install --force "notebooklm-py[mcp,browser,cookies,markdown,android,headless]==0.8.7"
notebooklm --version
```
- **Не ставь** extra `[mcp]` в общий Python-проект с FastAPI/Gradio (`fastmcp` может обновить несовместимые `starlette`/`pydantic`).
- Обновляй всегда через `uv`, а не `pip`.
- Для headless/Linux-сервера (без экрана) ставят extras `[server,mcp,android,headless,markdown]==0.8.7` с отдельным профилем и `--master-token`.

### Главные причины `unsupported` (проверять ДО жалоб на код)
| Причина | Симптом | Лечение |
|---|---|---|
| **VPN есть в браузере, но НЕ в терминале** | Сайт открывается в Chrome, а CLI получает `unsupported` / `not available in your country` / `403` | Включить TUN-режим VPN либо выставить `HTTPS_PROXY` / `ALL_PROXY` в терминале |
| **Google Workspace с политикой запрета** | Экран `Unsupported` / «недоступно для вашей организации» | Использовать личный `@gmail.com` или включить сервис в админке Workspace |
| **Неподдерживаемый тип файла или URL** | `HTTP 400` / `error_status` в источниках | См. матрицу форматов ниже (`.xlsx` → CSV, `.jsonl` → `.md`/`.txt`, аудио → транскрипт, `.md`-URL → HTML) |
| **Устаревший CLI `0.7.x`** | Ошибки RPC, нет MCP-сервера | Обновить через `uv tool install --force ...==0.8.7` |
| **Лимит рабочих источников превышен** | Всё сверх лимита падает в `error_status` | `notebooklm source clean -y` и второй блокнот-том |

---

## 1. Авторизация и MCP

```bash
# Локально (macOS / Windows / Linux с браузером)
notebooklm login --browser chrome
notebooklm auth check --test --passive --json   # должно быть status="ok", token_fetch=true
notebooklm list --json
```
- Никогда не передавай cookies, `master_token.json` или пароли в чат/Git.
- Импорт `--browser-cookies` нестабилен при повторах (Google ротирует `SIDTS`) — надёжнее интерактивный `notebooklm login`.
- Для `claude-desktop`, `claude-code`, `cursor`, `windsurf`:
  ```bash
  notebooklm mcp install claude-code
  ```
- Для Codex / Antigravity / Hermes: зарегистрируй stdio MCP-сервер с командой `notebooklm` и аргументом `["mcp"]`. Базовый набор — `38+` MCP tools (включая `source_search` и `--read-only`).
- Проверка готовности: `python3 scripts/smoke_check.py --full`.

---

## 2. Базовый цикл

```bash
notebooklm list --limit 20 --no-truncate
notebooklm create "Тема проекта" --use --json
notebooklm source add "<url|файл|текст>" --json
notebooklm ask "Главные выводы по источникам?" --json
```
Во всех командах можно передавать `-n <notebook_id>`, чтобы не зависеть от «текущего» блокнота.

---

## 3. Источники (поддерживаемые и `unsupported` форматы)

| Формат | Команда | Статус |
|---|---|---|
| Веб-страница (HTML) | `source add "<url>" --type url` | ✅ |
| YouTube (если есть субтитры) | `source add "<youtube-url>"` | ✅ импортирует transcript |
| Текст напрямую | `source add "<текст>" --type text --title "..."` | ✅ |
| `.md`, `.txt`, `.csv` | `source add path/to/file.md` | ✅ `.md` — лучший формат для переписок и логов |
| `.pdf`, `.docx`, `.pptx`, `.epub` | `source add path/to/file.pdf` | ✅ |
| Изображение `.png`/`.jpg`/`.webp` | `source add path/to/img.png` | ✅ (OCR/vision) |
| Google Drive | `source add-drive <id> <title> --mime-type google-doc\|google-slides\|google-sheets\|pdf` | ✅ |
| **Аудио `.mp3`/`.wav`/`.m4a`** | — | ❌ `unsupported` → сначала транскрибируй в `.md`/`.txt` |
| **Excel `.xlsx`** | — | ❌ `HTTP 400` → сохрани в `.csv` или Google Sheets |
| **`.jsonl`** | — | ❌ `HTTP 400` → конвертируй в `.md`/`.txt` |
| **`.md`-URL веб-доков** | — | ❌ `error` → бери HTML-URL без `.md` |

Полезные команды источников:
- **Deep Research:** `source add-research "<запрос>" --mode fast|deep --from web|drive --import-all|--cited-only [--no-wait]`
- **Discovery без импорта:** `research discover "<запрос>" -n <NB> --json`
- **Поиск фрагментов:** `source search "<запрос>" -n <NB> --limit 5 --json`
- **Управление:** `source list`, `source get <id>`, `source wait <id>`, `source fulltext <id> -f markdown -o out.md`, `source delete <id>`, `source clean -y` (сносит ошибки и дубли).

---

## 4. Чат, цитаты и 5 ролей-персон

- `notebooklm ask "<вопрос>" -n <NB> --json` (флаги: `-s <source_id>` сузить к источнику, `-c <conv_id>` продолжить, `--new -y` с чистого листа, `--save-as-note`, `--prompt-file`).
- **5 готовых ролей-персон** (тексты для копирования лежат в [`references/team-personas.md`](references/team-personas.md)): `critic`, `strategist`, `teacher`, `copywriter`, `engineer`.
- Установка персоны (длинную кириллицу передавай через файл без `"`, `$`, бэктиков и `\`):
  ```bash
  notebooklm configure --persona "$(cat persona.txt)" --response-length longer -n <NB>
  ```
- **Грабли персоны:** `--mode` и `--persona` **взаимоисключающие** (`--mode` молча стирает кастомную персону!). Нужна развёрнутость + своя роль → не трогай `--mode`, добавляй `--response-length longer`.
- После смены персоны проверяй: `notebooklm ask "Какая роль тебе задана? Процитируй первую строку" -n <NB> --json`.

---

## 5. Артефакты Studio (`generate` → `download`)

| Тип | Генерация | Скачивание | Примечание |
|---|---|---|---|
| `audio` (подкаст) | `generate audio "<промпт>" --language ru --no-wait` | `download audio out.m4a` | ~3–7 мин, ~30–40 МБ |
| `video` | `generate video "<промпт>" --format explainer --language ru --no-wait` | `download video out.mp4` | ~15 мин, ~50–60 МБ |
| `slide-deck` | `generate slide-deck --no-wait` | `download slide-deck sd.pdf` (или `--format pptx`) | Правка слайда: `generate revise-slide "..." --artifact <id> --slide N` |
| `quiz` / `flashcards` | `generate quiz --difficulty medium --no-wait` | `download quiz q.md --format markdown\|json\|html` | **`quiz` НЕ принимает `--language`** — указывай язык в промпте! |
| `infographic` | `generate infographic --no-wait` | `download infographic ig.png` | ~3–5 мин |
| `data-table` | `generate data-table "<описание>" --no-wait` | `download data-table dt.csv` | ~1–2 мин |
| `mind-map` | `generate mind-map --kind note-backed` | `download mind-map mm.json` | Синхронно, **без `--wait`** |
| `report` | Часто нестабилен (не сохраняется) | — | Надёжнее `ask "..." --json` или `ask --save-as-note` |

- Несколько артефактов можно запускать **параллельно** с `--no-wait`, затем опрашивать `artifact list -n <NB> --json`.
- Персона фиксируется **в момент старта `generate`** (можно давать разным артефактам разные роли).
- Экспорт в Drive: `artifact export <id> --title "..." --type docs|sheets`.
- Если скачивание тяжёлого файла (20–60 МБ) рвётся через VPN/прокси, пробуй напрямую: файл лежит на публичном Google CDN (`env -u ALL_PROXY -u HTTPS_PROXY -u HTTP_PROXY notebooklm download ...`).

---

## 6. Проверенные грабли

1. **Лимиты источников:** Free = `50`, Plus = `100`, Pro = `300`, Ultra = `500–600` рабочих на блокнот. Сверх лимита CLI принимает файлы молча, но они уходят в `error_status`. Лечится `source clean -y` и созданием блокнота-«тома 2».
2. **Лимит персоны — `10 000` СИМВОЛОВ, не байт.** На macOS `wc -m` при не-UTF-8 локали считает байты (завышает кириллицу почти вдвое). Проверяй через `python3 -c "print(len(open('persona.txt').read()))"`.
3. **Разбивка больших экспортов:** режь по полному тексту блока (до лимита ~500 тыс. слов/источник), а не построчно по `\n`.
4. **`add-research --import-all` может врать статусом в stderr:** истина — только счётчик `notebooklm metadata -n <NB> | grep "Sources ("` до и после.
5. **Разрывы стрима `ask` на прокси:** при `incomplete chunked read` передавай `--json`.
6. **Удаление источников:** удаляй строго по `id` (`source delete <id>`), не по названию.
7. **Проверка `is_owner: false`:** на расшаренных блокнотах флаг в `list` может врать; проверяй `notebooklm share status -n <NB>`.
8. **Технические заявления про код:** модель в NotebookLM любит додумывать нереализованные фичи — всегда сверяй выводы с исходным кодом и используй персону `engineer`.
