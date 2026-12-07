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

REGISTRY = Path(__file__).resolve().parents[2] / "pack/digital-platform/typical-errors-registry.yaml"
ENTRY_FIELDS = ("id", "type", "wrong", "right", "kinds", "rule", "source", "origin", "confidence", "status")
SOURCE_KINDS = {"club", "course", "fpf", "pack", "session", "bank", "chat"}
STATUSES = {"draft", "confirmed", "retired"}
HANDLE = re.compile(r"(?<!\w)@\w{2,}|systemsworld\.club/u/")


def load():
    return yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))


def check_structure(doc):
    errors = []
    types = {}
    for t in doc["types"]:
        if t["slug"] in types:
            errors.append(f"тип {t['slug']} повторяется")
        types[t["slug"]] = t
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
        if e.get("status") not in STATUSES:
            errors.append(f"{eid}: статус {e.get('status')} не из {sorted(STATUSES)}")
        src = e.get("source") or {}
        if src.get("kind") not in SOURCE_KINDS or not src.get("ref"):
            errors.append(f"{eid}: источник без вида или ссылки (правило 2)")
        if src.get("kind") == "club" and not (src.get("date") and src.get("author_of_fix")):
            errors.append(f"{eid}: запись из клуба без даты или автора поправки")
        if e.get("source_says") and not e.get("resolution"):
            errors.append(f"{eid}: source_says без resolution (расхождение с источником требует решения)")
        for key in ("wrong", "right", "rule", "source_says"):
            if HANDLE.search(str(e.get(key, ""))):
                errors.append(f"{eid}: в поле {key} ник или ссылка на участника клуба (правило 4)")
    decided = {d["date"] for d in doc.get("decisions", [])}
    for d in doc.get("decisions", []):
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
        for task_id in e.get("trainer_task") or []:
            if task_id not in tasks:
                errors.append(f"{e['id']}: задание {task_id} не найдено в банке")
    for t in tasks.values():
        for ref in re.findall(r"te-\d{3}", str((t.get("provenance") or {}).get("source_ref", ""))):
            if ref not in ids:
                errors.append(f"{t['id']}: ссылка на несуществующую запись {ref}")
    print(f"{'тип':42} {'записей':>8} {'confirmed':>10} {'с заданием':>11}")
    for slug in (t["slug"] for t in doc["types"]):
        rows = [e for e in doc["entries"] if e["type"] == slug]
        if rows:
            print(f"{slug:42} {len(rows):8} {sum(e['status']=='confirmed' for e in rows):10} {sum(bool(e.get('trainer_task')) for e in rows):11}")
    return errors


def main(argv):
    doc = load()
    errors = check_structure(doc)
    if "--coverage" in argv:
        errors += coverage(doc, argv[argv.index("--coverage") + 1])
    for line in errors:
        print("ОШИБКА:", line)
    print(f"typical-errors-registry: {len(doc['types'])} типов, {len(doc['entries'])} записей, нарушений {len(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
