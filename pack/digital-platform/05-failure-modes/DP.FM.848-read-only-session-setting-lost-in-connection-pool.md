---
id: DP.FM.848
name: "Защита «только чтение» через настройку сессии теряется в пуле соединений"
name_ru: "Запрет записи на настройке сессии не держится в пуле"
name_en: "A read-only guard set as a session setting does not hold across a connection pool"
type: failure-mode
status: draft
created: "2026-12-14"
valid_from: "2026-11-11"
pack: PACK-digital-platform
domain: digital-platform / production-database-access
schema_version: 1
trust: observed
epistemic_stage: forming
summary: "Скрипт сверки рабочей базы должен был только читать, но запрет держался на настройке сессии, которая не переходит на другое соединение пула."
related:
  see_also: [DP.FM.442, DP.D.326, DP.M.343]
tags: [read-only, connection-pool, production-db, guarantee-scope]
source: "git commit bc7ef9130d в DS-my-strategy (inbox/WP-5/WP-5.md — Ф79)"
source_capture: "DS-my-strategy/inbox/captures/2026-11.md — «Защита «только чтение» через настройку сессии не держится в пуле соединений…»"
extraction_report: "DS-my-strategy/inbox/extraction-reports/2026-11-25-inbox-check.md"
source_candidate: 4
---

# Запрет записи на настройке сессии не держится в пуле

## Механизм отказа

Гарантия «только чтение» задана настройкой сессии. В пуле следующий запрос может пойти по другому соединению без этой настройки, и запись станет возможной.

## Прецедент

Скрипт сверки рабочей базы (WP-5 Ф79) получил такой дефект. Холодная проверка другой моделью нашла его до запуска на живой базе. Исправление — все чтения внутри явной транзакции `READ ONLY`.

## Противодействие

Привязывать гарантию к единице, которая охватывает все операции: транзакция `READ ONLY` или роль без прав на запись, а не состояние отдельного соединения. DP.FM.442 и DP.D.326 описывают другую опасность настройки сессии в пуле — нестабильный `search_path`; здесь теряется запрет записи.

## Тест обнаружения

Проверить, на чём держится запрет записи при смене соединения пула. Настройка только сессии или соединения воспроизводит этот режим отказа.
