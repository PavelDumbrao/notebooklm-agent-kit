# notebooklm-agent-kit — подключение Google NotebookLM руками ИИ-агента

Готовый публичный набор для **Antigravity**, **Claude Code**, **Codex**, **Cursor**, **OpenCode**, **Hermes** и других ИИ-агентов: подробный промпт установки (`PROMPT.md`), технический регламент (`AGENTS.md`), автопроверка на реальный запуск и отсутствие `unsupported` (`scripts/smoke_check.py`) и **3 очищенных боевых скилла** (CLI + 5 ролей-персон, 70+ сценариев применения, итерационный Deep Research).

Базовая проверенная версия upstream: [`teng-lin/notebooklm-py`](https://github.com/teng-lin/notebooklm-py) **`v0.8.7`**.

---

## Быстрый старт (1 минута)

Скопируйте эту фразу и отправьте своему ИИ-агенту:

```text
Склонируй репозиторий https://github.com/PavelDumbrao/notebooklm-agent-kit, прочитай PROMPT.md и AGENTS.md, установи и подключи мне Google NotebookLM (CLI + MCP + все 3 скилла из репозитория) и прогони полную проверку python3 scripts/smoke_check.py --full, чтобы убедиться, что всё реально работает и нет ошибки unsupported.
```

Агент сам проверит ОС и сеть, установит `notebooklm-py 0.8.7` изолированно, безопасно запустит вход в браузере (вы не передаёте пароль или куки в чат!), установит 3 скилла, подключит MCP и докажет работу сквозным тестом: создание блокнота → источник → `ask` с цитатой → удаление тестового блокнота.

---

## Что внутри репозитория

```text
notebooklm-agent-kit/
├── README.md                                  # Этот обзор и таблица анти-unsupported
├── PROMPT.md                                  # Подробный пошаговый промпт для агентов
├── AGENTS.md                                  # Правила безопасности и приёмки для агента
├── scripts/
│   └── smoke_check.py                         # Stdlib Python-проверка (--full E2E, анти-unsupported)
├── skills/
│   ├── notebooklm-cli/
│   │   ├── SKILL.md                           # Полный справочник CLI, форматы, артефакты, грабли
│   │   └── references/
│   │       └── team-personas.md               # 5 ролей-персон (critic, strategist, teacher, copywriter, engineer)
│   ├── notebooklm-usecases/
│   │   └── SKILL.md                           # Playbook прикладных сценариев (YouTube→TG, контент, курсы, продажи)
│   └── notebooklm-deep-research/
│       └── SKILL.md                           # Итерационный Deep Research + аудит доверия источников (A/B/C/D)
├── .gitignore
└── LICENSE                                    # MIT
```

---

## Почему возникает ошибка `unsupported` и как это решается

| Симптом / причина | Как проявляется | Решение |
|---|---|---|
| **Геоблок / несовпадение VPN браузера и терминала** | В браузере NotebookLM открывается, а CLI возвращает `unsupported`, `not available in your country` или `403` | Включить TUN-режим VPN либо прокинуть `HTTPS_PROXY` / `ALL_PROXY` в терминал, где запускается `notebooklm` |
| **Google Workspace / корпоративный аккаунт** | Экран «Unsupported» или «NotebookLM отключён администратором» | Войти через личный `@gmail.com` или включить NotebookLM в админке Workspace |
| **Неподдерживаемый формат источника** | `HTTP 400` / `error_status` при загрузке `.xlsx`, `.jsonl`, `.mp3/.wav/.m4a` или `.md`-URL | `.xlsx` → CSV или Google Sheets (`add-drive`); `.jsonl` → `.md`/`.txt`; аудио → сначала транскрипт; веб-доки → HTML-URL без `.md` |
| **Старая версия `0.7.x` или конфликт зависимостей** | Падения RPC, нет `mcp`, устаревший error contract | Изолированная установка `uv tool install --force "notebooklm-py[mcp,browser,cookies,markdown,android,headless]==0.8.7"` |
| **Превышение лимита источников** | Записи сверх квоты падают в красные `error_status` (Free 50 / Plus 100 / Pro 300 / Ultra 500+) | `notebooklm source clean -y` и разбиение базы на второй блокнот-том |

---

## Ручной запуск проверки (`scripts/smoke_check.py`)

Скрипт работает на стандартной библиотеке Python 3 (без `pip install`). Никогда не печатает куки, токены или пароли.

```bash
# Базовая проверка: версия >= 0.8.7, сеть без unsupported, auth check, list --json
python3 scripts/smoke_check.py

# Полная боевая E2E-проверка: create -> source add -> wait -> ask с проверкой кода -> delete
python3 scripts/smoke_check.py --full

# Машиночитаемый вывод (для агентов и CI)
python3 scripts/smoke_check.py --full --json
```

---

## Безопасность

- Авторизация выполняется **только пользователем** в открывшемся окне браузера (`notebooklm login --browser chrome`).
- Не передавайте пароли Google, коды 2FA, cookies, `master_token.json` или содержимое `~/.notebooklm/` в чат с агентом, в Git или в логи.
- Используйте выделенный Google-аккаунт для headless/серверных сценариев (`--master-token`).

## Лицензия

MIT. Upstream CLI: [teng-lin/notebooklm-py](https://github.com/teng-lin/notebooklm-py).
