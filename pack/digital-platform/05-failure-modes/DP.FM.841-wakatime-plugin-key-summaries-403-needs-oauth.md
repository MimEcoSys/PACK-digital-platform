---
id: DP.FM.841
name: "Plugin-ключ WakaTime отвечает 403 на произвольные даты: нужен личный OAuth-токен"
name_ru: "Plugin-ключ WakaTime не годится для произвольных дат"
name_en: "WakaTime plugin API key gets 403 on summaries; arbitrary dates need a personal OAuth token"
type: failure-mode
status: draft
created: "2026-12-14"
valid_from: "2026-11-15"
pack: PACK-digital-platform
domain: digital-platform / external-api-auth
schema_version: 1
trust: observed
epistemic_stage: forming
summary: "Ключ плагина проходит на /status_bar/today, но получает 403 на users/current/summaries; за произвольные даты нужен личный OAuth-токен."
related:
  see_also: [DP.FM.036]
tags: [wakatime, api-auth, fallback, day-close]
source: "git commit 389fcf8832 в DS-my-strategy (scripts/day-close-prepare.sh), 2026-11-15"
source_capture: "DS-my-strategy/inbox/captures/2026-11.md — «WakaTime plugin-ключ отвечает 403 на /summaries…»"
extraction_report: "DS-my-strategy/inbox/extraction-reports/2026-11-24-inbox-check-8.md"
source_candidate: 1
---

# Plugin-ключ WakaTime: 403 на произвольных датах

**Симптом.** HTTP-запрос с Basic-авторизацией по plugin-ключу получает 403 «API Keys are only for plugins» на `users/current/summaries?start=…&end=…`.

**Причина.** Для произвольных дат нужен личный OAuth-токен; plugin-ключ предназначен для эндпойнтов плагина.

**Обход и его граница.** `users/current/status_bar/today` работает с plugin-ключом, но отдаёт только сегодняшние данные. Его можно использовать, только если вызывающий код гарантирует «закрываемая дата = сегодня». Для прошлой даты нужен личный OAuth-токен.

**Правило.** Перед выбором эндпойнта проверять тип ключа и диапазон дат; при несовпадении не подставлять «сегодня» молча.
