---
id: DP.M.351
name: "Neon pgbouncer advisory lock: 20×30s retry + infinite reconnect outer loop"
type: method
domain: asyncpg-worker / neon-serverless / advisory-lock
trust: experiential
epistemic_stage: confirmed
status: active
valid_from: 2026-06-19
schema_version: 1
source: "session 2026-06-18, commit 9a64f5c (DS-IT-systems activity-hub); дополнение 2026-12-25 — РП-7 Ф313, пределы ожидания в примере (РП-170, пакет 52)"
related:
  extends: [DP.M.206]
  see_also: [DP.FM.230, DP.FM.334, DP.FM.099, DP.M.620]
tags: [asyncpg, neon, pgbouncer, advisory-lock, retry, reconnect, worker-resilience, bounded-close, half-open-tcp]
---

# DP.M.351 — Neon pgbouncer advisory lock: 20×30s retry + infinite reconnect outer loop

## Проблема

Neon pgbouncer держит Postgres-сессию живой ~5 минут после разрыва asyncpg-соединения. `pg_advisory_lock`, захваченный на этой сессии, остаётся удержанным — новый экземпляр воркера получает `pg_try_advisory_lock = false` в течение этих 5 минут.

Старый паттерн 9×10s (90 сек) недостаточен: при рестарте воркера за <5 мин новый экземпляр упирался в удержанный lock и тоже завершался с ошибкой.

## Forces

_Какие конкурирующие давления удерживает метод._

| Force | Tension |
|-------|---------|
| Быстрый fail для видимости проблемы ↔ длинный retry-window для реального восстановления | Короткий таймаут (9×10s) быстрее сигнализирует об ошибке, но не переживает 5-минутный hold Neon pgbouncer; длинный (20×30s) устойчивее, но задерживает диагностику реального сбоя |
| Простой retry ↔ двухуровневый inner/outer loop | Один плоский цикл retry проще читать, но не различает «lock ещё держится» (нужно подождать) и «соединение оборвалось» (нужен reconnect) — два разных класса сбоя требуют разной реакции |
| Ресурсная экономия (CPU/сеть) ↔ частота проверки lock | Более редкие проверки (30s) экономнее к ресурсам простаивающего воркера, но реже замечают освобождение lock — компромисс между idle-нагрузкой и задержкой захвата |
| Graceful degradation (return None) ↔ громкий fail (raise) | Тихий возврат не роняет процесс, но и не триггерит restart-политику оркестратора; raise завершает процесс некрасиво, зато включает внешний механизм восстановления |
| Вежливое закрытие ↔ гарантированный возврат управления | `close()` корректно завершает обмен с сервером, но на полуоборванном сокете может не вернуться; `terminate()` возвращает управление сразу, ценой незавершённой серверной сессии |

## Решение

```python
_LOCK_RETRY_ATTEMPTS = 20   # 20 × 30s = 10 min — покрывает 5-мин hold Neon pgbouncer
_LOCK_RETRY_INTERVAL_SEC = 30
_STEP_TIMEOUT_SEC = 30      # пример из РП-7 Ф313, не замер на activity-hub
_CLOSE_TIMEOUT_SEC = 5      # пример из РП-7 Ф313
_NET_ERRORS = (asyncpg.InterfaceError, ConnectionDoesNotExistError, OSError, asyncio.TimeoutError)


async def _close_bounded(conn: asyncpg.Connection) -> None:
    try:
        await asyncio.shield(asyncio.wait_for(conn.close(), timeout=_CLOSE_TIMEOUT_SEC))
    except asyncio.CancelledError:
        if not conn.is_closed():
            conn.terminate()
        raise
    except Exception:
        if not conn.is_closed():
            conn.terminate()


async def _connect_and_lock(dsn: str, lock_key: int) -> asyncpg.Connection:
    while True:
        conn = None
        try:
            conn = await asyncpg.connect(
                dsn, statement_cache_size=0, timeout=_STEP_TIMEOUT_SEC
            )
            for attempt in range(_LOCK_RETRY_ATTEMPTS):
                got = await conn.fetchval(
                    "SELECT pg_try_advisory_lock($1)", lock_key,
                    timeout=_STEP_TIMEOUT_SEC,
                )
                if got:
                    return conn
                log.debug("lock attempt %d/%d failed, sleeping %ds",
                          attempt + 1, _LOCK_RETRY_ATTEMPTS, _LOCK_RETRY_INTERVAL_SEC)
                await asyncio.sleep(_LOCK_RETRY_INTERVAL_SEC)
            log.warning("lock not acquired in %ds — reconnecting",
                        _LOCK_RETRY_ATTEMPTS * _LOCK_RETRY_INTERVAL_SEC)
        except _NET_ERRORS as exc:
            # Таймаут или сетевой сбой остаётся внутри outer loop: служба переподключается.
            log.warning("connect or lock query failed: %s — reconnecting", exc)
        except BaseException:
            # Отмена задачи и прочие выходы не оставляют соединение и advisory lock висеть.
            if conn is not None and not conn.is_closed():
                await _close_bounded(conn)
            raise
        if conn is not None and not conn.is_closed():
            await _close_bounded(conn)
        await asyncio.sleep(_LOCK_RETRY_INTERVAL_SEC)
        # Успешный return выше возвращает соединение, не закрывая его.
```

## Ключевые параметры

| Параметр | Значение | Обоснование |
|---------|---------|-------------|
| `LOCK_RETRY_ATTEMPTS` | 20 | 20 × 30s = 10 мин > 5-мин Neon pgbouncer hold window |
| `LOCK_RETRY_INTERVAL_SEC` | 30 | Баланс CPU idle / актуальность проверки |
| `STEP_TIMEOUT_SEC` | 30 | Предел одного подключения и запроса lock. Пример из РП-7 Ф313; на activity-hub не замерялся |
| `CLOSE_TIMEOUT_SEC` | 5 | Предел вежливого закрытия, затем `terminate()`. Пример из РП-7 Ф313 |
| Outer loop | бесконечный, каждый сетевой шаг ограничен | Reconnect при сетевом сбое без завершения процесса; таймаут обрабатывается внутри цикла |

## Дополнительные ловушки

1. **`set_type_codec` пересоздаётся на каждом reconnect.** Кастомные type codecs asyncpg (jsonb, json) привязаны к соединению — при переподключении теряются. Пример:
   ```python
   # Вызывать после каждого connect, не только один раз при старте
   await conn.set_type_codec("jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog")
   ```

2. **`health.internal_metrics` должна существовать ДО деплоя воркеров.** Если таблица не создана (отсутствует migration), heartbeat-записи молча падают — алертер не видит воркера.

3. **`raise RuntimeError(...)` при исчерпании всех попыток** — обязателен для срабатывания `ON_FAILURE` политики Railway/systemd (см. DP.FM.230).

4. **Закрытие и запрос — сетевые шаги с собственным пределом.** `await conn.close()` без предела на полуоборванном сокете может не вернуться: исключения нет, и `except Exception` не помогает. Цикл встаёт, процесс остаётся живым, поэтому перезапуск по ненулевому коду не срабатывает. Закрытие ограничивают по времени и затем вызывают `terminate()`; подключение и запрос lock — своим пределом. Таймаут и сетевые ошибки обрабатывают внутри внешнего цикла, чтобы служба повторяла подключение, а не завершалась. Тот же предел нужен на закрытие в блоке остановки.

   **Прецедент РП-7 Ф313, 17–19.11.2026.** Воркер проекций потерял связь с базой и замолчал при переподключении; около 30 часов не обрабатывались события. Причина «закрытие без предела» — вывод из кода и журнала, воспроизведением не подтверждён. По записи РП, исправление ограничило закрытие пятью секундами с последующим `terminate()`, сетевые шаги — 30 секундами; по таймауту процесс завершался для внешнего перезапуска. Эти значения не замерялись на activity-hub. Смежные механизмы — DP.FM.334, DP.FM.099, DP.M.620.

## Bias-Annotation

_Куда систематически съезжает внимание практикующего._

| Bias | Direction of distortion |
|------|--------------------------|
| «Локально lock освобождается мгновенно — 5 минут это теория» | Внимание фиксируется на поведении при чистом разрыве соединения (dev-окружение), а не на реальном hold-window managed pgbouncer в проде |
| «Retry-параметры — деталь реализации, подберу число позже» | 20×30s воспринимается как произвольная константа, а не как расчётная величина, привязанная к конкретному внешнему таймауту провайдера — при смене провайдера/плана параметр не пересматривается |
| «Если retry настроен — воркер устойчив, больше проверять нечего» | Внимание останавливается на факте наличия retry-цикла и не идёт дальше к вопросу, что произойдёт при исчерпании (тихий возврат vs громкий сбой) |
| «Один воркер починили — остальные по аналогии в порядке» | Фикс проверяется на одном инстансе, а не на всех воркерах, использующих тот же advisory-lock паттерн — систематическая уязвимость остаётся в необновлённых копиях |
| «`except Exception` вокруг `close()` — значит, закрытие безопасно» | Внимание на исключениях, а не на времени: на полуоборванном сокете ошибки нет, есть ожидание без конца |

## Условия применимости

- asyncpg-воркер с `pg_advisory_lock` или `pg_try_advisory_lock` на Neon Serverless (pooler endpoint)
- Railway / systemd с политикой restart on non-zero exit
- Воркер статeless (advisory lock + bootstrap идемпотентны)

## Связи

- **DP.M.206** — общий метод fast-fail-and-restart: наш метод = конкретная реализация условия п.5 («Retry-with-backoff на старте»)
- **DP.FM.230** — FM return-вместо-raise: этот метод предполагает корректное завершение через raise при реальном исчерпании всех попыток
- **DP.FM.334** — ожидание сети без предела в очереди пула; здесь — закрытие и запрос lock
- **DP.FM.099** — тихий разрыв виден только по активному запросу с таймаутом
- **DP.M.620** — сигнал «живо» замечает зависание, но не прерывает его

## Контекст

Три воркера (profiler_subscriber_neon, stage_transition_listener, anonymization_worker) замерзали из-за связки: (1) Neon pgbouncer 5-мин hold, (2) `return None` при неудаче (FM.230), (3) Railway не перезапускал. Фикс в commit 9a64f5c заменил 9×10s на 20×30s + infinite outer loop + raise при исчерпании. Верифицировано 2026-06-18: все три воркера стабильно работают.

2026-12-25: пример дополнен пределами ожидания закрытия, подключения и запроса lock; таймауты обрабатываются внутри цикла переподключения (РП-170, пакет 52, отчёт 2026-12-02-inbox-check-2, кандидат 3). Значения 5 и 30 секунд взяты из другого воркера; причина зависания 17.11 не воспроизведена.
