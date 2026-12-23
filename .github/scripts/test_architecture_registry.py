"""Built tables DP.ARCH.001 §5.1, §5.3, §6.1 and their registry checks (WP-73 F10)."""
import copy
import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SPEC = importlib.util.spec_from_file_location("architecture_registry", HERE / "architecture-registry.py")
ar = importlib.util.module_from_spec(SPEC)
sys.path.insert(0, str(HERE))
SPEC.loader.exec_module(ar)

SUBSYSTEM = {"id": "keeper", "name": "Хранитель", "system": "платформа", "status": "существует",
             "purpose": "хранит", "method": "м", "work_products": "р", "method_state": "уточняется"}
FIXTURE = {
    "subsystems.yaml": {"subsystems": [SUBSYSTEM]},
    "modules.yaml": {"modules": [
        {"id": "api", "name": "api", "kind": "программа", "system": "платформа", "status": "существует",
         "aliases": ["api (главный воркер)"], "purpose": "принимает | вызовы", "calls_unresolved": ["шина (не построена)"]},
        {"id": "agent", "name": "агент", "kind": "программа", "system": "платформа", "status": "проектируется",
         "purpose": "думает"},
        {"id": "project", "name": "Проект баз", "kind": "проект баз данных", "system": "платформа",
         "status": "существует", "purpose": "кластер"},
        {"id": "db:inner", "name": "база inner", "kind": "база данных", "system": "платформа",
         "status": "существует", "purpose": "внутри проекта"},
        {"id": "db:ledger", "name": "база ledger", "kind": "база данных", "system": "платформа",
         "status": "существует", "purpose": "журнал"},
        {"id": "hook", "name": "hook", "kind": "программа", "system": "IWE", "status": "существует",
         "purpose": "у пользователя"},
    ]},
    "environment.yaml": {
        "environment": [
            {"id": "Cloud", "aliases": [], "purpose": "исполняет", "impact": "всё встанет"},
            {"id": "ModelA", "aliases": [], "purpose": "отвечает A"},
            {"id": "Git", "aliases": [], "label": "Git (хостинг)", "purpose": "хранит код", "impact": "нет выпуска"},
            {"id": "ModelB", "aliases": [], "purpose": "отвечает B"},
        ],
        "environment_groups": [
            {"label": "Модели: A, B", "members": ["ModelA", "ModelB"], "purpose": "генерация", "impact": "нет ответов"}],
        "sites": [
            {"id": "Cloud Workers", "owner": "аккаунт организации", "environment": "Cloud"},
            {"id": "машина пользователя", "label": "Машина пользователя", "owner": "пользователь"},
            {"id": "редактор", "owner": "пользователь"},
        ],
    },
    "links.yaml": {
        "method_relations": {"version": 1, "items": []},
        "performs": [{"module": m, "subsystem": "keeper", "when": "всегда"} for m in ("api", "agent", "db:ledger")],
        "located_in": [{"module": "db:inner", "in": "project"}, {"module": "db:ledger", "in": "project"}],
        "calls": {"snapshot": "проба", "items": [
            {"from": "api", "to": "agent", "verb": "вызывает"},
            {"from": "api", "to": "agent", "verb": "обращается"},
            {"from": "api", "to": "db:inner", "verb": "пишет"},
            {"from": "api", "to": "Cloud", "verb": "обращается"},
        ]},
        "deployed": {"snapshot": "проба", "items": [
            {"module": "api", "site": "Cloud Workers"},
            {"module": "project", "site": "Cloud Workers"},
            {"module": "db:inner", "site": "Cloud Workers"},
            {"module": "db:ledger", "site": "Cloud Workers"},
            {"module": "agent", "site": "машина пользователя", "instance": "сервер"},
            {"module": "hook", "site": "редактор"},
        ]},
        "paths": [],
    },
}


def write_fixture(folder: Path, data):
    for name, content in data.items():
        (folder / name).write_text(yaml.safe_dump(content, allow_unicode=True, sort_keys=False))


class RegistryCase(unittest.TestCase):
    def registry(self, mutate=None):
        data = copy.deepcopy(FIXTURE)
        if mutate:
            mutate(data)
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        write_fixture(folder, data)
        return ar.Registry(folder)


class TablesTest(RegistryCase):
    def test_51_lists_modules_with_calls_then_unresolved_links(self):
        rows = ar.table_51(self.registry(), "")
        self.assertEqual(rows, [
            "| Модуль | Что делает | Обращается к |", "| --- | --- | --- |",
            "| api (главный воркер) | принимает / вызовы | agent, Проект баз (база inner), Cloud, шина (не построена) |",
            "| агент (agent, проектируется) | думает | - |",
            "| Проект баз (project) | кластер | - |",
            "| база ledger (db:ledger) | журнал | - |",
        ])

    def test_53_merges_a_group_at_its_first_member(self):
        rows = ar.table_53(self.registry(), "")
        self.assertEqual(rows[2:], [
            "| Cloud | исполняет | всё встанет |",
            "| Модели: A, B | генерация | нет ответов |",
            "| Git (хостинг) | хранит код | нет выпуска |",
        ])

    def test_61_groups_by_instance_and_skips_sites_without_platform_modules(self):
        rows = ar.table_61(self.registry(), "")
        self.assertEqual(rows[2:], [
            "| Cloud Workers | аккаунт организации | api, Проект баз, база ledger |",
            "| Машина пользователя | пользователь | экземпляр сервер: agent |",
        ])

    def test_label_51(self):
        """§5.1 keeps the name the other tables use for the module."""
        reg = self.registry()
        bot = {"id": "bot", "name": "bot", "kind": "программа", "status": "существует", "aliases": ["Telegram-бот"]}
        stand = {"id": "stand", "name": "стенд чата", "kind": "программа", "status": "существует",
                 "aliases": ["чат"]}
        api = {"id": "api", "name": "api", "kind": "программа", "status": "проектируется",
               "aliases": ["api", "api (главный воркер)"]}
        reg.module_by_id.update(bot=bot, stand=stand, api=api)
        self.assertEqual(ar.module_51_label(reg, bot), "bot")
        self.assertEqual(ar.module_51_label(reg, stand), "стенд чата (stand)")
        self.assertEqual(ar.module_51_label(reg, api), "api (главный воркер; проектируется)")


class ValidationTest(RegistryCase):
    def errors(self, mutate):
        return ar.validate(self.registry(mutate))

    def test_fixture_is_valid(self):
        self.assertEqual(ar.validate(self.registry()), [])

    def assert_error(self, mutate, fragment):
        errors = self.errors(mutate)
        self.assertTrue(any(fragment in e for e in errors), errors)

    def test_group_without_impact(self):
        self.assert_error(lambda d: d["environment.yaml"]["environment_groups"][0].pop("impact"), "нет полей impact")

    def test_group_with_unknown_member(self):
        self.assert_error(lambda d: d["environment.yaml"]["environment_groups"][0]["members"].append("X"),
                          "неизвестная система окружения X")

    def test_member_of_two_groups(self):
        def mutate(d):
            groups = d["environment.yaml"]["environment_groups"]
            groups.append({**groups[0], "label": "Ещё", "members": ["ModelA"]})
        self.assert_error(mutate, "входит в группы")

    def test_single_row_without_impact(self):
        self.assert_error(lambda d: d["environment.yaml"]["environment"][0].pop("impact"), "Cloud: нет поля impact")

    def test_site_without_owner(self):
        self.assert_error(lambda d: d["environment.yaml"]["sites"][0].pop("owner"), "нет полей id или owner")

    def test_site_with_unknown_provider(self):
        self.assert_error(lambda d: d["environment.yaml"]["sites"][0].update(environment="Nope"),
                          "неизвестная система окружения Nope")

    def test_site_without_modules(self):
        self.assert_error(lambda d: d["environment.yaml"]["sites"].append({"id": "пусто", "owner": "кто-то"}),
                          "площадка пусто не несёт ни одного модуля")

    def test_duplicate_placement(self):
        self.assert_error(lambda d: d["links.yaml"]["deployed"]["items"].append({"module": "api", "site": "Cloud Workers"}),
                          "повтор размещения")

    def test_empty_instance(self):
        self.assert_error(lambda d: d["links.yaml"]["deployed"]["items"][4].update(instance=" "), "пустой экземпляр")

    def test_unresolved_twice(self):
        self.assert_error(lambda d: d["modules.yaml"]["modules"][0]["calls_unresolved"].append("шина: не построена"),
                          "повторяет «шина (не построена)»")

    def test_unresolved_type(self):
        self.assert_error(lambda d: d["modules.yaml"]["modules"][0].update(calls_unresolved="шина"),
                          "calls_unresolved должен быть списком непустых строк")

    def test_group_label_twice(self):
        def mutate(d):
            d["environment.yaml"]["environment"].append({"id": "ModelC", "aliases": [], "purpose": "отвечает C"})
            groups = d["environment.yaml"]["environment_groups"]
            groups.append({**groups[0], "members": ["ModelC"]})
        self.assert_error(mutate, "повтор подписи «Модели: A, B»")

    def test_group_members_type(self):
        self.assert_error(lambda d: d["environment.yaml"]["environment_groups"][0].update(members="ModelA"),
                          "members должен быть списком")

    def test_site_id_twice(self):
        self.assert_error(lambda d: d["environment.yaml"]["sites"].append({"id": "редактор", "owner": "кто-то"}),
                          "площадка: повтор id редактор")

    def test_target_without_row(self):
        self.assert_error(lambda d: d["links.yaml"]["calls"]["items"].append({"from": "api", "to": "hook", "verb": "вызывает"}),
                          "модуль api обращается к hook, у которого нет строки в §5.1")

    def test_link_both_resolved_and_unresolved(self):
        self.assert_error(lambda d: d["modules.yaml"]["modules"][0]["calls_unresolved"].append("Cloud"),
                          "указан и как связь, и как неразрешённая ссылка")


DOC = """# Документ
### 4.1. Платформа
<!-- architecture-registry:begin 4.1 -->
старое
<!-- architecture-registry:end 4.1 -->
### 5.1. Платформа
ручной текст до
<!-- architecture-registry:begin 5.1 -->
| старая | таблица |
<!-- architecture-registry:end 5.1 -->
ручной текст после
### 5.3. Системы окружения платформы
<!-- architecture-registry:begin 5.3 -->
<!-- architecture-registry:end 5.3 -->
### 6.1. Платформа
<!-- architecture-registry:begin 6.1 -->
<!-- architecture-registry:end 6.1 -->
### 11.1а. Подсистема → модуль
<!-- architecture-registry:begin 11.1а -->
<!-- architecture-registry:end 11.1а -->
хвост
"""


class RenderDocumentTest(RegistryCase):
    def test_only_text_between_markers_changes(self):
        doc, errors = ar.render_document(self.registry(), DOC)
        self.assertEqual(errors, [])
        self.assertNotIn("| старая | таблица |", doc)
        self.assertIn("| api (главный воркер) |", doc)
        outside = lambda text: [line for line in text.splitlines() if "architecture-registry" not in line
                                and not line.startswith("|") and line != "старое"]
        self.assertEqual(outside(doc), outside(DOC))
        self.assertEqual(ar.render_document(self.registry(), doc), (doc, []))

    def test_missing_marker_is_an_error(self):
        _, errors = ar.render_document(self.registry(), DOC.replace("<!-- architecture-registry:end 6.1 -->\n", ""))
        self.assertTrue(any("§6.1: нет пары меток" in e for e in errors), errors)

    def test_markers_in_another_section_are_an_error(self):
        moved = DOC.replace("### 6.1. Платформа\n", "").replace(
            "### 5.3. Системы окружения платформы\n<!-- architecture-registry:begin 5.3 -->\n"
            "<!-- architecture-registry:end 5.3 -->\n",
            "### 5.3. Системы окружения платформы\n<!-- architecture-registry:begin 5.3 -->\n"
            "<!-- architecture-registry:end 5.3 -->\n### 6.2. IWE\n")
        _, errors = ar.render_document(self.registry(), moved)
        self.assertTrue(any("§6.1: метки сборки стоят не в разделе" in e for e in errors), errors)

    def test_unknown_marker(self):
        _, errors = ar.render_document(self.registry(), DOC + "<!-- architecture-registry:begin 9.9 -->\n")
        self.assertIn("DP.ARCH.001: метка сборки для неизвестного раздела «9.9»", errors)

    def test_foreign_marker_inside_is_an_error(self):
        broken = DOC.replace("| старая | таблица |", "<!-- architecture-registry:begin x -->")
        _, errors = ar.render_document(self.registry(), broken)
        self.assertTrue(any("§5.1: внутри пары меток сборки стоит чужая метка" in e for e in errors), errors)


class CliTest(unittest.TestCase):
    """build → check on a copy of the real pack; a hand edit inside a built table fails check."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        shutil.copytree(ROOT / ".github/scripts", self.root / ".github/scripts")
        shutil.copytree(ROOT / "pack/digital-platform", self.root / "pack/digital-platform")
        self.doc = self.root / "pack/digital-platform/02-domain-entities/DP.ARCH.001-platform-architecture.md"

    def run_cli(self, command):
        return subprocess.run([sys.executable, str(self.root / ".github/scripts/architecture-registry.py"), command],
                              capture_output=True, text=True).returncode

    def test_build_then_check_and_hand_edits(self):
        self.assertEqual(self.run_cli("build"), 0)
        self.assertEqual(self.run_cli("check"), 0)
        text = self.doc.read_text()
        self.doc.write_text(text.replace("| Площадка | Чей ресурс | Модули |", "| Площадка | Чей ресурс | Модули |\n| лишняя | строка | x |", 1))
        self.assertEqual(self.run_cli("check"), 1)
        self.assertIn("**Одна машина автора пока несёт", text)
        self.doc.write_text(text.replace("**Одна машина автора пока несёт", "**Одна машина автора всё ещё несёт", 1))
        self.assertEqual(self.run_cli("check"), 0)


if __name__ == "__main__":
    unittest.main()
