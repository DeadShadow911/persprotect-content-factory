# Контент-завод — инструкции для Claude Code

@AGENTS.md

## Дополнительно для Claude
- Статику через **Higgsfield MCP** исполняет Claude строго по [EXECUTOR.md](EXECUTOR.md) (журнал `jobs --attempt` до отправки,
  `--merge-file --for-attempt` после); в чате и у Hermes вместо этого — `gen` через Higgsfield CLI. Скилл прогона — `/nx-factory`
  (`../.claude/skills/nx-factory/SKILL.md`).
- Доработки завода: ТЗ → Codex в изолированной копии → своя проверка (тесты + живые промпты/картинки) → Codex-критик → установка с бэкапом.
  Порядок и грабли — [docs/development.md](docs/development.md). Codex не запускает ffmpeg в песочнице: видео- и anim-тесты гоняет Claude.
- Изменил код — обнови `docs/`, `python docs_ref.py`, при необходимости [HERMES.md](HERMES.md); иначе упадут `tests/test_docs.py` и `tests/test_hermes_manual.py`.
- Факты о проекте за пределами завода (кампании, деньги, кабинет) — в корневом `../CLAUDE.md` и каноне памяти; здесь только завод.
