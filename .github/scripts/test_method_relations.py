"""Contract and CLI probes for DP.ARCH.001 §4.2."""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import yaml

from method_relations import MethodRelations, PENDING


ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / ".github/scripts/architecture-registry.py"
TODAY = date(2026, 12, 12)
CALENDAR = "DP.METHOD.267"
METHOD = "DP.METHOD.053"
SUBSYSTEM = "shared-knowledge-provider"
TOOL = "test-provider:extract-notes"
PRIVATE = "https://internal.invalid/РП-616/session-detail"


def relation(kind, start_kind, start, end_kind, end, **fields):
    return {
        "kind": kind, "from": {"kind": start_kind, "key": start},
        "to": {"kind": end_kind, "key": end}, "source": "public/architecture", **fields,
    }


class MethodRelationsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        snapshot = ROOT / "pack/digital-platform/architecture-registry/methods.yaml"
        baseline = yaml.safe_load(snapshot.read_text(encoding="utf-8"))["methods"] if snapshot.exists() else []
        methods = {method["key"]: method for method in baseline}
        cases = [
            {"key": METHOD, "name": "Извлечение заметок", "status": "active", "public": True},
            {"key": "other", "name": "Другой метод", "status": "active", "public": True},
            {"key": "hidden", "name": "Закрытый метод", "status": "active"},
            {"key": CALENDAR, "name": "Подключение Google-календаря", "status": "draft"},
        ]
        methods.update({method["key"]: method for method in cases})
        self.methods = self.write("methods.yaml", {"version": 1, "methods": list(methods.values())})
        (self.folder / "skill.md").write_text("# Навык\n", encoding="utf-8")
        self.declaration = self.write("skill.yaml", {
            "version": 1,
            "tool": {"provider": "test-provider", "name": "extract-notes", "kind": "skill",
                     "description": "skill.md", "public": True},
            "implements_method": [{"method": METHOD, "step": "извлечение", "source": "skill.md"}],
        })
        self.helps = relation("helps_with_method", "subsystem", SUBSYSTEM,
                              "method", METHOD, step="извлечение", readiness="подтверждена")
        evidence = {"access": ["account"], "version": "2.0", "checked_on": "2026-12-10",
                    "valid_until": "2026-12-15"}
        self.check = dict(evidence, method=METHOD, scope="extract", status="пройдена",
                          confirmation=PRIVATE, publish=True, tools=[TOOL])
        self.window = relation("available_in", "subsystem", SUBSYSTEM, "window", "claude-code",
                               status="частично", capabilities=["extract"], method_checks=[self.check],
                               confirmation="private/release-probe", **evidence)
        self.reg = SimpleNamespace(
            subsystems=[{"id": SUBSYSTEM, "name": "Провайдер знаний"}],
            module_by_id={
                key: {"name": name, "human_interface": is_window, "kind": "программа"}
                for key, name, is_window in (("claude-code", "Claude Code", True),
                                             ("librechat-stand", "Стенд", True),
                                             ("gateway-mcp", "Шлюз", False))
            },
            links={"method_relations": {"version": 1, "items": [self.helps, self.window]}},
        )
        self.request = {"subsystem": SUBSYSTEM, "window": "claude-code", "method": METHOD,
                        "scope": "extract", "access": ["account"], "version": "2.0", "tool": TOOL}
        self.publication = {
            "version": 1, "access_conditions": {"account": "Аккаунт"}, "scopes": {"extract": "Извлечение"},
            "requests": [self.request],
        }

    def write(self, name, data):
        path = self.folder / name
        path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
        return path

    def assemble(self, **kwargs):
        return MethodRelations(self.reg, self.methods, [self.declaration], **kwargs)

    def cli(self, *args, script=CLI):
        return subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True,
                              text=True, encoding="utf-8")

    def test_three_kinds_and_public_allowlist(self):
        assembled = self.assemble()
        self.assertEqual({key[0] for key in assembled.rows},
                         {"helps_with_method", "available_in", "implements_method"})
        self.assertEqual(assembled.public_rows(self.publication, TODAY), [{
            "subsystem": "Провайдер знаний", "method": "Извлечение заметок", "window": "Claude Code",
            "status": "частично", "access": ["Аккаунт"], "tool": "extract-notes",
            "confirmation": {"scope": "Извлечение", "date": "2026-12-10", "version": "2.0"},
        }])

    def test_mismatch_and_expiry_cannot_claim_availability(self):
        for field, value in (("method", "other"), ("window", "librechat-stand"), ("version", "3.0"),
                             ("access", []), ("access", ["internal-condition"]), ("scope", "other")):
            with self.subTest(field=field, value=value):
                publication = dict(self.publication, requests=[dict(self.request, **{field: value})])
                row, = self.assemble().public_rows(publication, TODAY)
                self.assertEqual(row["status"], PENDING)
                self.assertNotIn("confirmation", row)
                self.assertNotIn("internal-condition", json.dumps(row))
        for day in (date(2026, 12, 9), date(2026, 12, 16)):
            row, = self.assemble().public_rows(self.publication, day)
            self.assertEqual(row["status"], PENDING)
        for day in (date(2026, 12, 10), date(2026, 12, 15)):
            row, = self.assemble().public_rows(self.publication, day)
            self.assertEqual(row["status"], "частично")

    def test_version_two_keeps_scope_when_confirmation_is_missing_or_expired(self):
        publication = dict(self.publication, version=2, requests=[
            self.request, dict(self.request, window="librechat-stand"),
            dict(self.request, scope="private-scope"),
        ])
        for earlier, later in (
            (self.window, self.check), (self.check, self.window),
        ):
            earlier["valid_until"] = "2026-12-13"
            later["valid_until"] = "2026-12-15"
            bot, neighbor, unknown = self.assemble().public_rows(publication, TODAY)
            self.assertEqual(bot["scope"], "Извлечение")
            self.assertEqual(bot["confirmation"], {
                "date": "2026-12-10", "version": "2.0", "validUntil": "2026-12-13",
            })
            self.assertEqual(neighbor["scope"], bot["scope"])
            self.assertEqual(neighbor["status"], PENDING)
            self.assertNotIn("confirmation", neighbor)
            self.assertIsNone(unknown["scope"])
            self.assertNotIn("private-scope", json.dumps(unknown))
            expired = self.assemble().public_rows(publication, date(2026, 12, 14))[0]
            self.assertEqual(expired["scope"], bot["scope"])
            self.assertEqual(expired["status"], PENDING)
            self.assertNotIn("confirmation", expired)

    def test_version_two_rejects_multiple_requests_for_one_public_cell(self):
        for alternate in (dict(self.request, version="3.0"), dict(self.request, access=[])):
            with self.subTest(alternate=alternate):
                publication = dict(self.publication, version=2, requests=[self.request, alternate])
                with self.assertRaisesRegex(ValueError, "один запрос"):
                    self.assemble().public_rows(publication, TODAY)

    def test_version_two_rejects_ambiguous_public_scope_names(self):
        for aliases in ({}, {"first": "Одинаковое название", "second": "Одинаковое название"}):
            with self.subTest(aliases=aliases):
                publication = dict(self.publication, version=2, scopes=aliases, requests=[
                    dict(self.request, scope="first"), dict(self.request, scope="second"),
                ])
                with self.assertRaisesRegex(ValueError, "публичные названия строки неоднозначны"):
                    self.assemble().public_rows(publication, TODAY)

    def test_version_two_rejects_distinct_windows_with_the_same_public_name(self):
        self.reg.module_by_id["librechat-stand"]["name"] = "Claude Code"
        publication = dict(self.publication, version=2, requests=[
            self.request, dict(self.request, window="librechat-stand", method="other"),
        ])
        with self.assertRaisesRegex(ValueError, "публичное название окна неоднозначно"):
            self.assemble().public_rows(publication, TODAY)

    def test_closed_failed_or_unverified_tool_check(self):
        for field, value in (("publish", False), ("status", "не пройдена"), ("tools", []),
                             ("valid_until", "2026-12-11")):
            with self.subTest(field=field, value=value):
                original = self.check[field]
                self.check[field] = value
                row, = self.assemble().public_rows(self.publication, TODAY)
                self.assertEqual(row["status"], PENDING)
                self.assertNotIn("confirmation", row)
                self.check[field] = original
        self.window["capabilities"] = ["unrelated"]
        row, = self.assemble().public_rows(self.publication, TODAY)
        self.assertEqual(row["status"], PENDING)

    def test_hidden_method_is_omitted(self):
        self.publication["requests"] = [dict(self.request, method="hidden")]
        self.assertEqual(self.assemble().public_rows(self.publication, TODAY), [])

    def test_duplicates_and_bad_endpoints(self):
        with self.assertRaisesRegex(ValueError, "повтор связи"):
            self.assemble(releases=[self.write("release.yaml", {"version": 1, "items": [self.window]})])
        with self.assertRaisesRegex(ValueError, "повторный ключ инструмента"):
            MethodRelations(self.reg, self.methods, [self.declaration, self.declaration])
        self.window["method_checks"].append(copy.deepcopy(self.check))
        with self.assertRaisesRegex(ValueError, "повтор.*method_checks"):
            self.assemble()
        self.window["method_checks"].pop()
        self.window["to"]["key"] = "gateway-mcp"
        with self.assertRaisesRegex(ValueError, "неизвестный ключ gateway-mcp"):
            self.assemble()
        self.window["to"]["kind"] = "tool"
        with self.assertRaisesRegex(ValueError, "недопустимые роды"):
            self.assemble()

    def test_status_fields_and_distinct_evidence(self):
        self.window["confirmation"] = self.window["source"]
        with self.assertRaisesRegex(ValueError, "адрес.*различаться"):
            self.assemble()
        del self.window["confirmation"]
        with self.assertRaisesRegex(ValueError, "обязательное.*confirmation"):
            self.assemble()
        self.window["status"] = "готовится"
        with self.assertRaisesRegex(ValueError, "пустая дата"):
            self.assemble()
        for field in ("checked_on", "valid_until", "capabilities", "method_checks"):
            del self.window[field]
        row, = self.assemble().public_rows(self.publication, TODAY)
        self.assertEqual(row["status"], PENDING)

    def test_calendar_is_a_project_only(self):
        helps = relation("helps_with_method", "subsystem", "iwe-calendar-project",
                         "method", CALENDAR, step="подключение", readiness="кандидат")
        window = relation("available_in", "subsystem", "iwe-calendar-project", "window", "claude-code",
                          status="готовится", version="prototype", access=[])
        project = self.write("calendar.yaml", {
            "version": 1, "subsystems": {"iwe-calendar-project": "Проект Календаря IWE"},
            "method_relations": {"version": 1, "items": [helps, window]},
        })
        with self.assertRaisesRegex(ValueError, "проектная выборка"):
            self.assemble(project=project).public_rows(self.publication, TODAY)
        result = self.cli("check", "--project", project, "--methods", self.methods)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.cli("publish", "--project", project)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        helps["from"]["key"] = SUBSYSTEM
        self.reg.links["method_relations"]["items"].append(helps)
        with self.assertRaisesRegex(ValueError, CALENDAR):
            self.assemble()

    def test_cli_public_projection_and_safe_failure(self):
        self.request.pop("tool")
        publication = self.write("publication.yaml", self.publication)
        result = self.cli("publish", "--publication", publication, "--methods", self.methods)
        self.assertEqual(result.returncode, 0, result.stderr)
        public = json.loads(result.stdout)
        self.assertEqual(public["version"], 1)
        self.assertEqual(public["rows"][0]["status"], PENDING)
        self.window["from"]["key"] = PRIVATE
        release = self.write("release.yaml", {"version": 1, "items": [self.window]})
        result = self.cli("publish", "--publication", publication, "--methods", self.methods, "--release", release)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertNotIn(PRIVATE, result.stderr)

    def test_cli_assembles_public_rows_from_separate_owners(self):
        script = self.folder / CLI.relative_to(ROOT)
        shutil.copytree(CLI.parent, script.parent, ignore=shutil.ignore_patterns("__pycache__"))
        relative_registry = Path("pack/digital-platform/architecture-registry")
        registry = self.folder / relative_registry
        shutil.copytree(ROOT / relative_registry, registry)
        links = registry / "links.yaml"
        data = yaml.safe_load(links.read_text(encoding="utf-8"))
        data["method_relations"] = {"version": 1, "items": [self.helps]}
        links.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
        # A check deliberately starts closed. The same proof may later be cleared for public use.
        today = datetime.now(timezone.utc).date().isoformat()
        for item in (self.window, self.check):
            item.update(checked_on=today, valid_until=today)
        self.check["publish"] = False
        publication = self.write("publication.yaml", dict(self.publication, version=2))
        release = self.write("release.yaml", {"version": 1, "items": [self.window]})
        args = ("publish", "--publication", publication, "--methods", self.methods,
                "--declaration", self.declaration, "--release", release)
        result = self.cli(*args, script=script)
        self.assertEqual(result.returncode, 0, result.stderr)
        pending = json.loads(result.stdout)
        self.assertEqual(pending["version"], 2)
        self.assertEqual(pending["rows"][0]["status"], PENDING)
        self.assertEqual(pending["rows"][0]["scope"], "Извлечение")
        self.check["publish"] = True
        self.write("release.yaml", {"version": 1, "items": [self.window]})
        result = self.cli(*args, script=script)
        self.assertEqual(result.returncode, 0, result.stderr)
        row, = json.loads(result.stdout)["rows"]
        self.assertEqual(row["status"], "частично")
        self.assertEqual(row["confirmation"], {"date": today, "version": "2.0", "validUntil": today})
        for private in (PRIVATE, "private/release-probe", self.helps["source"], METHOD, SUBSYSTEM):
            self.assertNotIn(private, result.stdout)


if __name__ == "__main__":
    unittest.main()
