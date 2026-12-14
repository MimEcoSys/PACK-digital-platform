---
id: DP.FM.842
name: "После правки слайдов вылезания проверены глазами только на изменённом слайде"
name_ru: "Вылезание текста после правки слайдов проверено выборочно"
name_en: "Slide text overflow checked by eye on edited slides only"
type: failure-mode
status: draft
created: "2026-12-14"
valid_from: "2026-11-15"
pack: PACK-digital-platform
domain: digital-platform / content-generation
schema_version: 1
trust: observed
epistemic_stage: forming
summary: "После добавления пункта в план и новых слайдов автоматический замер по обеим колодам нашёл вылезания, которые визуальная проверка изменённых слайдов пропустила."
related:
  see_also: [DP.FM.445]
tags: [slides, layout, overflow, verification]
source: "git commit 4fa820d в Programs, 2026-11-15"
source_capture: "DS-my-strategy/inbox/captures/2026-11.md — «Новый пункт в плане/оглавлении слайдов…»"
extraction_report: "DS-my-strategy/inbox/extraction-reports/2026-11-24-inbox-check-8.md"
source_candidate: 4
---

# Вылезание текста проверено только на изменённом слайде

**Симптом.** Пилот заметил, что текст не помещается на слайде, хотя агент до этого проверил новые слайды глазами.

**Причина.** Правка объёма текста затрагивает план в параллельной колоде и другие слайды; визуальная проверка только изменённых мест оставляет остальные без проверки.

**Правило.** После такой правки запускать автоматический замер вылезаний по всем слайдам всех версий колоды, а не только по изменённым. Проверка глазами дополняет замер, но не заменяет его.
