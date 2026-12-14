---
id: DP.FM.845
name: "Снятие обязательства закрытия привязано к объявленной peer-сессии, а не к доказанному пустому закрытию"
name_ru: "Пустое закрытие обычного разговора не снимает обязательство"
name_en: "Close obligation release is keyed to a declared peer session instead of a proven empty close"
type: failure-mode
status: draft
created: "2026-12-14"
valid_from: "2026-11-15"
pack: PACK-digital-platform
domain: digital-platform / session-lifecycle
schema_version: 1
trust: observed
epistemic_stage: forming
summary: "У обычного разговора с доказанным пустым закрытием путь снятия возвращал skipped_next_work; обязательство оставалось, и Stop-гейт блокировал после успешного закрытия."
related:
  see_also: [DP.FM.440, DP.FM.416, DP.FM.572, DP.FM.510, DP.M.569]
tags: [session-guard, close-obligation, stop-gate, proof-over-declaration]
source: "git commit 7652aef90f в DS-my-strategy (scripts/close_obligation.py); WP-561 Ф61; iwe-local-config #183"
source_capture: "DS-my-strategy/inbox/captures/2026-11.md:6589"
extraction_report: "DS-my-strategy/inbox/extraction-reports/2026-11-24-inbox-check-9.md"
source_candidate: 3
---

# Пустое закрытие обычного разговора не снимает обязательство

## Механизм

Автоматическое действие `peer-session-close` проверяло снимок `armed_under_peer_session`. У обычного разговора такого снимка нет, поэтому даже доказанное пустое закрытие получало `skipped_next_work`. Обязательство оставалось, а Stop-гейт блокировал последующую работу.

## Исправление

Отдельное действие `no-changes-close` снимает обязательство только после доказанного пустого закрытия: `route-release-empty` или объявленного закрытия без изменений кода. Снимок peer-сессии ему не нужен. Снятие не выполняется при идущем закрытии или ожидающем билете.

## Принцип и проверка

Допуск и снятие обязательства привязываются к доказанному состоянию, а не к названию категории. Для объявленной peer-сессии, пустого и обычного закрытия проверить, что обязательство снято и Stop-гейт пропускает. Отдельно проверить, что закрытие с изменениями освобождения не даёт.

## Границы

Находка холодной проверки по одному случаю; потери работы в источнике не описаны. Механизм сверен с `close_obligation.py`, а сам коммит исправления при извлечении не просматривался.
