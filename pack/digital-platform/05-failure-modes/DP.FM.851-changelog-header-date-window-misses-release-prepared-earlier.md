---
id: DP.FM.851
type: failure-mode
status: draft
created: "2026-12-14"
valid_from: "2026-11-16"
name: "Окно «сегодня или вчера» по дате заголовка changelog пропускает выпуск, подготовленный раньше"
name_ru: "Дата раздела changelog ≠ дата выпуска"
name_en: "A today-or-yesterday window on the changelog header date misses a release prepared earlier"
summary: "Уведомление о выпуске ищет раздел changelog по дате подготовки в заголовке. Если публикация позже окна, сообщение никогда не соберётся; привязка должна идти к факту публикации или явно введённой версии."
pack: PACK-digital-platform
domain: digital-platform / release-notification
schema_version: 1
trust: observed
epistemic_stage: forming
related:
  see_also: [DP.FM.807]
tags: [changelog, release, notification, date-window, trigger]
source: "git commit 2daa0406 в FMT-exocortex-template; WP-529, WP-617"
source_capture: "DS-my-strategy/inbox/captures/2026-11.md — «Окно «сегодня или вчера» по дате в заголовке changelog…» [feed:git-diff 2026-11-16]"
extraction_report: "DS-my-strategy/inbox/extraction-reports/2026-11-25-inbox-check-8.md"
source_candidate: 4
---

# DP.FM.851 — Дата раздела changelog ≠ дата выпуска

## Механизм отказа

Задача собирает уведомление по дате в заголовке раздела changelog в узком окне «сегодня или вчера». Дату записывают при подготовке раздела, а выпуск публикуют позже. После окна раздел уже никогда не будет выбран; ошибки при этом нет.

В источнике раздел 0.42.0 датирован 10.11, выпущен 16.11, поэтому автоматическое уведомление подписчиков не собралось бы.

## Противодействие

1. Привязывать уведомление к факту публикации: тегу, релизу или версии манифеста, а не к дате текста.
2. Сохранять необязательный ручной ввод версии с проверкой формата; без него поведение прежнее.
3. В описании выпуска перечислять, что именно не проверено, вместо вывода об успехе из найденной даты.

## Тест обнаружения

«Может ли выпуск, подготовленный до окна, быть опубликован сейчас и остаться без уведомления?» Да → воспроизведён этот режим отказа. Отдельно проверить явный ввод такой версии.
