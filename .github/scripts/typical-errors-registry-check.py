#!/usr/bin/env python3
"""Structure check and coverage report of the typical-errors registry (WP-629, DP.METHOD.266).

    typical-errors-registry-check.py                      # structure check, exit 1 on a violation
    typical-errors-registry-check.py --coverage <bank>    # + coverage of entries by trainer tasks

The check is structural: it does not judge whether an error is real (that is the methodologist's
confirmation step). Entry rules mirror the header of the registry file.
"""
import re
import sys
from pathlib import Path

import yaml

PACK_DIR = Path(__file__).resolve().parents[2] / "pack/digital-platform"
REGISTRY = PACK_DIR / "typical-errors-registry.yaml"
CONCEPT_KINDS = PACK_DIR / "concept-kinds-registry.yaml"
ENTRY_FIELDS = ("id", "type", "wrong", "right", "kinds", "rule", "source", "origin", "confidence", "status")
SOURCE_KINDS = {"club", "course", "fpf", "pack", "session", "bank", "chat"}
STATUSES = {"draft", "confirmed", "retired"}
ORIGINS = {"found", "derived"}
CONFIDENCE = {"high", "medium", "low"}
TYPE_STATUSES = {None, "candidate"}
MAX_QUOTE_WORDS = 25
HANDLE = re.compile(r"(?<!\w)@\w{2,}|systemsworld\.club/u/")


def load():
    return yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))


def check_structure(doc):
    errors = []
    allowed_kinds = {k["name"] for k in yaml.safe_load(CONCEPT_KINDS.read_text(encoding="utf-8"))["kinds"]}
    types = {}
    for t in doc["types"]:
        if t["slug"] in types:
            errors.append(f"тип {t['slug']} повторяется")
        types[t["slug"]] = t
        if t.get("status") not in TYPE_STATUSES:
            errors.append(f"тип {t['slug']}: статус {t.get('status')} не из {sorted(map(str, TYPE_STATUSES))}")
        for key in ("name", "test", "rule"):
            if not t.get(key):
                errors.append(f"тип {t['slug']}: нет поля {key} (правило 1: тип без проверочного вопроса не заводится)")
    seen = set()
    for e in doc["entries"]:
        eid = e.get("id", "?")
        for key in ENTRY_FIELDS:
            if not e.get(key) and e.get(key) is not False:
                errors.append(f"{eid}: нет поля {key}")
        if not re.fullmatch(r"te-\d{3}", str(eid)):
            errors.append(f"{eid}: id не вида te-NNN")
        if eid in seen:
            errors.append(f"{eid}: id повторяется")
        seen.add(eid)
        if e.get("type") not in types:
            errors.append(f"{eid}: неизвестный тип {e.get('type')}")
        if e.get("origin") not in ORIGINS or e.get("confidence") not in CONFIDENCE:
            errors.append(f"{eid}: origin или confidence вне допустимых значений")
        quote = str(e.get("source_says", ""))
        if len(quote.split()) > MAX_QUOTE_WORDS:
            errors.append(f"{eid}: цитата source_says длиннее {MAX_QUOTE_WORDS} слов (правило 3)")
        if e.get("status") not in STATUSES:
            errors.append(f"{eid}: статус {e.get('status')} не из {sorted(STATUSES)}")
        src = e.get("source") or {}
        if src.get("kind") not in SOURCE_KINDS or not src.get("ref"):
            errors.append(f"{eid}: источник без вида или ссылки (правило 2)")
        if src.get("kind") == "club" and not (src.get("date") and src.get("author_of_fix")):
            errors.append(f"{eid}: запись из клуба без даты или автора поправки")
        extra = [k for k in e.get("kinds", []) if k not in allowed_kinds]
        if extra:
            errors.append(f"{eid}: kinds вне словаря реестра понятий и родов: {extra} (правило 8; такие слова — в terms)")
        if e.get("status") == "retired" and not e.get("retired_reason"):
            errors.append(f"{eid}: retired без retired_reason")
        target = e.get("merged_into")
        if target:
            by_id = {x.get("id"): x for x in doc["entries"]}
            if target not in by_id:
                errors.append(f"{eid}: merged_into указывает на несуществующую запись")
            elif by_id[target].get("status") == "retired":
                errors.append(f"{eid}: слита в снятую запись {target}")
        if e.get("source_says") and not e.get("resolution"):
            errors.append(f"{eid}: source_says без resolution (расхождение с источником требует решения)")
        for key in ("wrong", "right", "rule", "source_says"):
            if HANDLE.search(str(e.get(key, ""))):
                errors.append(f"{eid}: в поле {key} ник или ссылка на участника клуба (правило 4)")
    decided = {d["date"] for d in doc.get("decisions", [])}
    for d in doc.get("decisions", []):
        for slug in d.get("affects_types", []):
            if slug not in types:
                errors.append(f"решение {d['date']}: тип {slug} не найден")
        for ref in d.get("affects", []):
            if ref not in seen:
                errors.append(f"решение {d['date']}: запись {ref} не найдена")
    if not decided:
        errors.append("нет раздела decisions")
    return errors


def coverage(doc, bank_dir):
    tasks = {}
    for f in sorted(Path(bank_dir).glob("*/*.yaml")):
        for t in yaml.safe_load(f.read_text(encoding="utf-8")).get("tasks", []):
            tasks[t["id"]] = t
    ids = {e["id"] for e in doc["entries"]}
    errors = []
    for e in doc["entries"]:
        if e["status"] == "retired" and e.get("trainer_task"):
            errors.append(f"{e['id']}: у снятой записи остались задания {e['trainer_task']}")
        for task_id in e.get("trainer_task") or []:
            if task_id not in tasks:
                errors.append(f"{e['id']}: задание {task_id} не найдено в банке")
    listed = {e["id"]: set(e.get("trainer_task") or []) for e in doc["entries"]}
    for t in tasks.values():
        for ref in re.findall(r"te-\d{3}", str((t.get("provenance") or {}).get("source_ref", ""))):
            if ref not in ids:
                errors.append(f"{t['id']}: ссылка на несуществующую запись {ref}")
            elif t["id"] not in listed[ref]:
                errors.append(f"{t['id']}: ссылается на {ref}, а запись задание не перечисляет (trainer_task)")
    print(f"{'тип':42} {'записей':>8} {'confirmed':>10} {'с заданием':>11}")
    for slug in (t["slug"] for t in doc["types"]):
        rows = [e for e in doc["entries"] if e["type"] == slug and e["status"] != "retired"]
        if rows:
            print(f"{slug:42} {len(rows):8} {sum(e['status']=='confirmed' for e in rows):10} {sum(bool(e.get('trainer_task')) for e in rows):11}")
    return errors


def main(argv):
    doc = load()
    errors = check_structure(doc)
    if "--coverage" in argv:
        i = argv.index("--coverage")
        if i + 1 >= len(argv):
            print("ОШИБКА: после --coverage нужен путь к папке банка заданий (…/personal-development/trainer/bank)")
            return 1
        errors += coverage(doc, argv[i + 1])
    for line in errors:
        print("ОШИБКА:", line)
    print(f"typical-errors-registry: {len(doc['types'])} типов, {len(doc['entries'])} записей, нарушений {len(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
