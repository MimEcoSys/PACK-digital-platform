---
id: DP.FM.846
name: "Расчёт денег или прав читает пустое производное поле и молча берёт значение по умолчанию"
name_ru: "Пустое производное поле молча заменено значением по умолчанию"
name_en: "A rights or money calculation reads an empty derived field and silently falls back to a default"
type: failure-mode
status: draft
created: "2026-12-14"
valid_from: "2026-11-11"
pack: PACK-digital-platform
domain: digital-platform / calculation-data-sources
schema_version: 1
trust: observed
epistemic_stage: forming
summary: "Пустое поле ступени в производном профиле дало всем Ученикам минимальный множитель и отказ в бонусе; начисления не падали, поэтому ошибку нашла только сверка на чтение."
related:
  see_also: [DP.FM.117, DP.FM.079]
tags: [silent-default, derived-data, calculation, reconciliation]
source: "git commit bc7ef9130d в DS-my-strategy (inbox/WP-5/WP-5.md — Ф79)"
source_capture: "DS-my-strategy/inbox/captures/2026-11.md — «Функция расчёта читала ступень из производного поля профиля…»"
extraction_report: "DS-my-strategy/inbox/extraction-reports/2026-11-25-inbox-check.md"
source_candidate: 2
---

# Пустое производное поле молча заменено значением по умолчанию

## Механизм отказа

Функция начисления брала ступень из `calculated_profile.rcs_current->'stage'`. Поле оказалось пустым, и запасной вариант подставил «ступень 1»: все Ученики получили минимальный множитель и отказ в бонусе. Начисления продолжали выполняться, поэтому тесты и мониторинг ошибку не показали.

## Прецедент

С 11.11.2026 затронуты все 2 374 начисления. Ошибку нашла сверка только на чтение (WP-5 Ф79). Рабочие источники ступени — двойник (`3_4_qualification`) и `learning.stage_transitions`.

## Противодействие

Расчёт, от которого зависят деньги или права, берёт данные из того же рабочего источника, что и остальные потребители. Пустое значение даёт отказ или явную отметку «неизвестно», а не значение по умолчанию.

## Тест обнаружения

Проверить источник каждого расчёта денег или прав и его поведение при пустом значении. Молчаливая подстановка значения по умолчанию воспроизводит этот режим отказа.
