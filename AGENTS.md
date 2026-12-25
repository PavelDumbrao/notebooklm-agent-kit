# AGENTS.md — инструкция для ИИ-агента

Этот репозиторий — готовый комплект для подключения **Google NotebookLM** (`notebooklm-py 0.8.7`, CLI + MCP + 3 скилла + E2E-проверка отсутствия `unsupported`).

## Порядок работы
1. Прочитай [`PROMPT.md`](PROMPT.md) и [`skills/notebooklm-cli/SKILL.md`](skills/notebooklm-cli/SKILL.md).
2. Проверь ОС, `python3`, `uv` и сетевой доступ к `https://notebooklm.google.com/` **из терминала** (частая причина `unsupported` — VPN включён только в браузере, но не в терминале).
3. Устанавливай `notebooklm-py` строго изолированно через `uv tool install --force "notebooklm-py[mcp,browser,cookies,markdown,android,headless]==0.8.7"`. Не ставь `[mcp]` в общий Python-окружение с FastAPI/Gradio и не обновляй `uv`-venv через `pip`.
4. Авторизацию (`notebooklm login --browser chrome`) всегда проходит пользователь сам в браузере.
5. Скопируй `skills/notebooklm-cli`, `skills/notebooklm-usecases`, `skills/notebooklm-deep-research` в папку скиллов текущего агента и подключи MCP (`notebooklm mcp install <client>` или stdio `notebooklm mcp`).
6. Приёмка обязательна: выполни `python3 scripts/smoke_check.py --full` и добейся `0` ошибок `unsupported` и `exit code 0`.

## Жёсткие запреты безопасности
- Никогда не проси у пользователя пароль Google, 2FA-коды, cookies, содержимое `~/.notebooklm/` или `master_token.json`.
- Никогда не печатай значения секретов/токенов/кук в чат, логи, коммиты или issue.
- Не нажимай Google Terms / «Принимаю» / CAPTCHA за пользователя.
- Перед загрузкой проектных файлов в NotebookLM обязательно прогоняй скан на секреты (`.env`, `sk-`, `AIza`, `ghp_`, JWT, private keys).

## Чек-лист анти-`unsupported`
- **Сеть/регион:** терминал должен выходить через поддерживаемый регион (`TUN`-режим VPN или `HTTPS_PROXY`/`ALL_PROXY`).
- **Аккаунт:** личный `@gmail.com` либо Google Workspace, где NotebookLM включён администратором.
- **Форматы источников (частый `HTTP 400` / `unsupported`):**
  - `.xlsx` ❌ → `.csv` или Google Sheets через `source add-drive`.
  - `.jsonl` ❌ → `.md` или `.txt`.
  - `.mp3`/`.wav`/`.m4a` upload ❌ → предварительная транскрибация в `.md`/`.txt`.
  - `.md`-URL веб-доков ❌ → HTML-страница без `.md`.
- **Лимиты:** `Free = 50`, `Plus = 100`, `Pro = 300`, `Ultra = 500–600` рабочих источников на блокнот. Лимит персоны = `10 000` **символов** (мерь `python3 len()`, не `wc -m`).
- **Версия:** строго `>= 0.8.7` (устаревшие `0.7.x` не поддерживаются).

## Структура
- `PROMPT.md` — полный промпт для ученика и агента.
- `scripts/smoke_check.py` — stdlib Python 3 проверка (`--full`, `--json`, `--keep-notebook`, `--profile`).
- `skills/notebooklm-cli/` — полный справочник CLI, матрица форматов, Studio-артефакты, грабли, `references/team-personas.md`.
- `skills/notebooklm-usecases/` — прикладные сценарии и prompt-шаблоны.
- `skills/notebooklm-deep-research/` — итерационный Deep Research loop и шкала доверия источников.
