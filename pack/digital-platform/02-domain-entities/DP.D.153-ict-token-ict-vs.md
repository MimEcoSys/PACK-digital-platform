---
id: DP.D.153
name: "ICT-токен (ict_...) ≠ Ory OAuth (claude.ai / VS Code коннектор)"
type: distinction
pack: PACK-digital-platform
domain: digital-platform
trust: confirmed
epistemic_stage: observed
status: active
valid_from: 2026-06-19
created: 2026-07-19
updated: 2026-12-05
source: "миграция из 01B-distinctions.md (РП170 Ф2, 2026-07-19)"
see_also: []
schema_version: 1
---

# DP.D.153: ICT-токен (ict_...) ≠ Ory OAuth (claude.ai / VS Code коннектор)

| Аспект | ICT-токен | Ory OAuth (OIDC) |
|--------|-----------|-----------------|
| **Формат** | `ict_...` строка | Ory refresh_token / JWT access_token |
| **Клиент** | Claude Code CLI (`.mcp.json`), только ранее выданный токен | claude.ai, VS Code extension, Claude Code CLI (с 03.12.2026) |
| **Получение** | закрыто 03.12.2026 (обмен кода отвечает 410); до этого - `POST /internal/auth/exchange` + auth-код из бота | OIDC Authorization Code flow через Hydra |
| **Видимость** | Показывается в `/my_clients` бота | НЕ показывается в `/my_clients` |
| **Хранение** | `.mcp.json` в проекте | Ory token store |
| **Без токена** | до 03.12.2026 Claude Code CLI ходил как T0 (базовый набор, без тира); теперь входит через шлюз | Нет доступа к gateway |

> **Изменение 03.12.2026 (РП-262, решение пилота).** Новые ICT-токены не выдаются: обмен кода (`POST /internal/auth/exchange`) отвечает 410, `/connect_external` в боте открывает обычный мастер `/connect`. Ранее выданные ICT-токены проверяются, обновляются и отзываются до даты прекращения, которую назначит пилот. Даты включения по ботам - DP.SC.190.

> **Изменение 05.12.2026 (РП-262).** Последний действовавший клиентский пропуск `ict_` (Claude Code, выдан 18.06.2026, не использовался с 20.06.2026) отозван владельцем кнопкой в `/my_clients` рабочего бота. Действующих клиентских пропусков нет. Пропуска с тем же префиксом бот ещё может выдавать на один вызов для сохранения результата диагностики от имени человека (РП-578, aisystant/aist_bot#477; выключатель по умолчанию выключен, пропуск отзывается сразу после вызова) — поэтому проверка пропусков в боте и шлюзе пока сохраняется.

**Как выбрать сейчас (с 03.12.2026):** любой клиент - claude.ai, VS Code, Claude Code CLI - подключается входом через шлюз (Ory OAuth, браузерный вход), отдельный пропуск не нужен. ICT-токен - устаревший механизм: новый получить нельзя, ранее выданный (`IWE_ICT_TOKEN`, `ict_token` в `~/.iwe/config.yaml`, `Authorization: Bearer ict_...` в `.mcp.json`) работает до даты прекращения.

**Тест различения (диагностика):** «Виден ли мой коннект в `/my_clients` бота?»
- Да → ранее выданный ICT-токен (Claude Code CLI)
- Нет → Ory OAuth (вход через шлюз: claude.ai / VS Code / Claude Code CLI)

**Почему различение остаётся:** ICT и Ory — независимые механизмы авторизации, не взаимозаменяемые; по строке `Bearer ict_...` в чужом `.mcp.json` видно, что человек на старом пути и после даты прекращения потеряет вход. До 03.12.2026 Claude Code CLI без ICT-токена ходил как анонимный T0; теперь он входит через шлюз.

**Дополнение (JWT кэш):** Ory JWT кэшируется ~1 час и может содержать устаревший тир. Когда JWT говорит T1 — gateway обязан делать DB-fallback для актуального тира пользователя.

**Связано с:** [DP.D.087] (OAuth pending state in-memory ≠ externalized), [DP.FM.153] (intermittent 401 static key).

**Источник:** session WP-5 (2026-06-18-ict-token-mcp-auth).
