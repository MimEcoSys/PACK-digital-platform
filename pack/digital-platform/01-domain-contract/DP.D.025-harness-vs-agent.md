---
id: DP.D.025
name: "Harness \u2260 Agent"
name_ru: Упряжь ≠ агент
type: distinction
status: active
summary: "Harness (\u0443\u043f\u0440\u044f\u0436\u044c/\u043e\u0431\u0432\u044f\u0437\u043a\u0430) \u043e\u043f\u0440\u0435\u0434\u0435\u043b\u044f\u0435\u0442 \u0440\u0435\u0437\u0443\u043b\u044c\u0442\u0430\u0442 \u0431\u043e\u043b\u044c\u0448\u0435, \u0447\u0435\u043c \u043c\u043e\u0449\u043d\u043e\u0441\u0442\u044c \u0430\u0433\u0435\u043d\u0442\u0430/\u043c\u043e\u0434\u0435\u043b\u0438"
created: 2026-02-17
edition: "2026-02"
trust:
  F: 3
  G: external
  R: 0.8
related:
  integrates_with: [DP.SOTA.002, DP.SOTA.006, DP.D.023, DP.D.029]
  see_also: [DP.SOTA.013, DP.M.007]
tags: [harness-engineering, agent, environment, openai, inductive-bias]
---

# Harness (Упряжь) ≠ Agent (Агент)

## Различение

| Harness (упряжь/обвязка) | Agent (агент/модель) |
|--------------------------|---------------------|
| Среда, ограничения, контекст, обратная связь | Исполнитель (LLM, человек) |
| Определяет качество результата | Выполняет работу |
| Проектируется инженером | Обучается / масштабируется |
| Контекст + ограничения + валидация | Способности + знания + рассуждение |
| Улучшение = переделка среды | Улучшение = смена модели / обучение |

## Почему важно

Эксперимент Can Boluk (2026): изменение только обвязки (edit tool mechanism) улучшило результаты 15 LLM на 5-14 п.п. без переобучения. Слабейшие модели получили наибольший прирост. OpenAI (2026): команда из 3-7 инженеров за 5 месяцев создала 1M строк кода, где ни одна строка не написана вручную — за счёт качества harness, а не модели.

**Принцип:** Когда агент (или человек) ошибается — искать дефект не в агенте, а в среде: чего не хватает (инструментов, ограждений, документации).

## Тест

Для улучшения результата — нужно менять агента (обучать, заменять на более мощного)? Или достаточно улучшить среду (контекст, ограничения, валидацию)? Если второе эффективнее — harness > agent.

## Три компонента harness (OpenAI)

1. **Context Engineering** — всё знание локально в репозитории, agent legibility, progressive disclosure
2. **Architectural Constraints** — механическое принуждение правил через линтеры и тесты (taste invariants)
3. **Garbage Collection** — непрерывный рефакторинг, ежедневный сбор плохих паттернов

## Аналогия: IWE как harness для интеллекта

| Harness (код, OpenAI) | IWE / Экзокортекс (интеллект) |
|------------------------|-------------------------------|
| Context Engineering | Pack + MCP (знания навигабельны) |
| Architectural Constraints | FPF/SPF (рамки корректности) |
| Garbage Collection | Code-scan + Extractor (гигиена знаний) |
| Agent legibility | Knowledge legibility |
| Template harness | Template-exocortex |

## Harness как Inductive Bias

Harness для AI-агента — это аналог **inductive bias** в машинном обучении: набор ограничений, отсекающих бесплодные области поиска и направляющих в продуктивные (DP.SOTA.013).

| ML | Платформа |
|----|-----------|
| Innate bias (архитектура: трансформер, JEPA) | Архитектура платформы (3-слойная, DP.ARCH.001) |
| Inductive bias (обучение: данные, curriculum) | Harness (контекст, ограничения, валидация) |
| Принципы (0→1→2→3) | FPF → SPF → Pack → CLAUDE.md |

Статья «From Kepler to Newton» (arxiv 2602.06923): три минимальных inductive bias — spatial smoothness, stability, temporal locality — превращают трансформер из curve-fitter в «физика». Аналогия: три компонента harness (Context Engineering + Architectural Constraints + Garbage Collection) превращают LLM из «кабинетного учёного» в полезного агента.

> Источники: OpenAI «Harness Engineering» (2026-02-11), Can Boluk «The Harness Problem» (2026-02-12), Martin Fowler «Harness Engineering» (2026), Левенчук «Как поумнеть» (2026-02-19)
