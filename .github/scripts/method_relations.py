"""Validate the method relations defined in DP.ARCH.001 §4.2 and project them for /iwe."""
import re
from datetime import date

import yaml


KINDS = {
    "helps_with_method": ("subsystem", "method"),
    "available_in": ("subsystem", "window"),
    "implements_method": ("tool", "method"),
}
AVAILABLE = {"работает", "частично"}
PENDING = "проверка ожидается"
VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,63}")
TOOL_KEY = re.compile(r"[A-Za-z0-9_.-]+:[A-Za-z0-9_.-]+")


def read_mapping(path):
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: ожидается YAML-словарь")
    return data


def check_version(data, *allowed):
    allowed = allowed or (1,)
    if type(data.get("version")) is not int or data["version"] not in allowed:
        versions = " или ".join(map(str, allowed))
        raise ValueError(f"связи методов: требуется версия схемы {versions}")


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def require_text(record, *fields):
    for field in fields:
        if not nonempty(record.get(field)):
            raise ValueError(f"обязательное текстовое поле: {field}")


def string_set(values):
    if not isinstance(values, list) or not all(nonempty(item) for item in values):
        raise ValueError("ожидается список непустых строк")
    if len(set(values)) != len(values):
        raise ValueError("повтор в списке")
    return frozenset(values)


def checked_dates(record):
    checked = date.fromisoformat(str(record["checked_on"]))
    until = date.fromisoformat(str(record["valid_until"]))
    if until < checked:
        raise ValueError("срок подтверждения раньше даты проверки")
    return checked, until


def check_context(record):
    require_text(record, "version")
    if not VERSION.fullmatch(record["version"]):
        raise ValueError("недопустимый формат версии выпуска")
    string_set(record["access"])


def check_evidence(record):
    check_context(record)
    require_text(record, "confirmation")
    checked_dates(record)


def method_index(path, project):
    if path is None:
        return {}
    data = read_mapping(path)
    check_version(data)
    methods = {}
    for method in data["methods"]:
        require_text(method, "key", "name", "status")
        if method["status"] not in ("active", "draft"):
            raise ValueError("статус метода: ожидается active или draft")
        if type(method.get("public", False)) is not bool:
            raise ValueError("public у метода: ожидается true или false")
        key = method["key"]
        if key in methods:
            raise ValueError(f"повтор ключа метода: {key}")
        methods[key] = method
    return {key: method for key, method in methods.items() if project or method["status"] == "active"}


def declaration_rows(paths):
    tools = {}
    rows = []
    for path in paths:
        data = read_mapping(path)
        check_version(data)
        tool = data["tool"]
        require_text(tool, "provider", "name", "description", "kind")
        if tool["kind"] not in ("skill", "mcp", "bot"):
            raise ValueError("род инструмента: ожидается skill, mcp или bot")
        if type(tool.get("public", False)) is not bool:
            raise ValueError("public у инструмента: ожидается true или false")
        key = f"{tool['provider']}:{tool['name']}"
        if not TOOL_KEY.fullmatch(key) or key in tools:
            raise ValueError(f"неверный или повторный ключ инструмента: {key}")
        if not path.with_name(tool["description"]).is_file() or path.name == tool["description"]:
            raise ValueError(f"{path.name}: описание инструмента должно лежать рядом с декларацией")
        tools[key] = tool
        for item in data["implements_method"]:
            require_text(item, "method", "step", "source")
            rows.append({
                "kind": "implements_method",
                "from": {"kind": "tool", "key": key},
                "to": {"kind": "method", "key": item["method"]},
                "step": item["step"],
                "source": item["source"],
            })
    return tools, rows


def section_rows(data):
    check_version(data)
    rows = data["items"]
    if not isinstance(rows, list):
        raise ValueError("method_relations.items: ожидается список")
    if any(row["kind"] == "implements_method" for row in rows):
        raise ValueError("implements_method поступает только из декларации владельца")
    return rows


def availability_checks(row, methods, tools):
    check_context(row)
    status = row.get("status")
    if status == "готовится":
        fields = ("checked_on", "valid_until", "confirmation", "method_checks", "capabilities")
        if any(row.get(field) for field in fields):
            raise ValueError("для «готовится» используются основание плана и пустая дата проверки")
        return {}
    if status not in AVAILABLE:
        raise ValueError("неизвестный статус доступности")
    check_evidence(row)
    if status == "частично" and not string_set(row.get("capabilities", [])):
        raise ValueError("для «частично» требуются проверенные возможности")

    checks = {}
    for check in row.get("method_checks", []):
        method = check["method"]
        if method in checks or method not in methods:
            raise ValueError(f"повтор или неизвестный ключ в method_checks: {method}")
        require_text(check, "scope")
        check_evidence(check)
        if check.get("status") not in ("пройдена", "не пройдена"):
            raise ValueError("статус пробы: ожидается «пройдена» или «не пройдена»")
        if type(check.get("publish", False)) is not bool:
            raise ValueError("publish: ожидается true или false")
        if string_set(check.get("tools", [])) - tools.keys():
            raise ValueError("неизвестный инструмент в method_checks")
        if check["confirmation"] == row["source"]:
            raise ValueError("адрес основания и адрес проверки метода должны различаться")
        checks[method] = check
    return checks


class MethodRelations:
    def __init__(self, reg, methods_path, declarations, releases=(), project=None):
        self.project = project is not None
        self.methods = method_index(methods_path, project is not None)
        self.subsystems = {item["id"]: item["name"] for item in reg.subsystems}
        self.windows = {
            key: value["name"] for key, value in reg.module_by_id.items()
            if value.get("human_interface") is True and value["kind"] == "программа"
        }
        self.tools, rows = declaration_rows(declarations)
        if "method_relations" in reg.links:
            rows.extend(section_rows(reg.links["method_relations"]))
        for path in releases:
            supplied = section_rows(read_mapping(path))
            if any(row["kind"] != "available_in" for row in supplied):
                raise ValueError("из закрытой выборки принимаются только связи available_in")
            rows.extend(supplied)
        if project is not None:
            extra = read_mapping(project)
            check_version(extra)
            for key, name in extra["subsystems"].items():
                if key in self.subsystems or not nonempty(name):
                    raise ValueError(f"неверный или повторный проектный ключ: {key}")
                self.subsystems[key] = name
            rows.extend(section_rows(extra["method_relations"]))

        self.rows = {}
        self.checks = {}
        known = {
            "subsystem": self.subsystems, "window": self.windows,
            "method": self.methods, "tool": self.tools,
        }
        for row in rows:
            kind = row["kind"]
            ends = (row["from"], row["to"])
            if tuple(end["kind"] for end in ends) != KINDS.get(kind):
                raise ValueError(f"{kind}: недопустимые роды концов связи")
            for end in ends:
                if end["key"] not in known[end["kind"]]:
                    raise ValueError(f"{kind}: неизвестный ключ {end['key']}")
            key = (kind, ends[0]["key"], ends[1]["key"])
            if key in self.rows:
                raise ValueError(f"повтор связи: {key}")
            require_text(row, "source")
            if kind == "helps_with_method":
                require_text(row, "step")
                if row.get("readiness") not in ("кандидат", "подтверждена"):
                    raise ValueError("готовность: ожидается «кандидат» или «подтверждена»")
                if self.methods[key[2]]["status"] == "draft" and row["readiness"] != "кандидат":
                    raise ValueError("черновой метод допустим только как кандидат в проектной пробе")
            elif kind == "available_in":
                self.checks[key] = availability_checks(row, self.methods, self.tools)
                if row.get("confirmation") == row["source"]:
                    raise ValueError("адрес основания и адрес подтверждения статуса должны различаться")
            self.rows[key] = row

    def public_rows(self, publication, today):
        if self.project:
            raise ValueError("проектная выборка не публикуется")
        check_version(publication, 1, 2)
        with_scope_and_expiry = publication["version"] == 2
        terms = publication["access_conditions"]
        scopes = publication["scopes"]
        if not all(nonempty(label) for label in (*terms.values(), *scopes.values())):
            raise ValueError("публичные названия условий и областей должны быть непустыми")

        rows = []
        seen = set()
        public_cells = set()
        public_groups = {}
        public_windows = {}
        for request in publication["requests"]:
            require_text(request, "subsystem", "window", "method", "scope")
            check_context(request)
            subsystem, window, method = (request[key] for key in ("subsystem", "window", "method"))
            tool = request.get("tool")
            key = (subsystem, window, method, tool, request["scope"], request["version"],
                   string_set(request["access"]))
            if key in seen:
                raise ValueError("повтор запроса публичной выдачи")
            seen.add(key)
            method_info = self.methods.get(method)
            if method_info is None or subsystem not in self.subsystems or window not in self.windows:
                raise ValueError("неизвестный ключ в запросе публичной выдачи")
            if tool is not None and tool not in self.tools:
                raise ValueError("неизвестный инструмент в запросе публичной выдачи")
            if not method_info.get("public") or (tool is not None and not self.tools[tool].get("public")):
                continue
            access_known = all(term in terms for term in request["access"])
            row = {
                "subsystem": self.subsystems[subsystem],
                "window": self.windows[window],
                "method": method_info["name"],
                "status": PENDING,
                "access": [terms[term] for term in request["access"]] if access_known else [],
            }
            if with_scope_and_expiry:
                row["scope"] = scopes.get(request["scope"])
            if tool is not None:
                row["tool"] = self.tools[tool]["name"]
            if with_scope_and_expiry:
                if public_windows.setdefault(row["window"], window) != window:
                    raise ValueError("связи методов: публичное название окна неоднозначно")
                group = (row["subsystem"], row["method"], row["scope"], row.get("tool"))
                source_group = (subsystem, method, request["scope"], tool)
                if public_groups.setdefault(group, source_group) != source_group:
                    raise ValueError("связи методов: публичные названия строки неоднозначны")
                cell = (*group, row["window"])
                if cell in public_cells:
                    raise ValueError("связи методов: у строки в одном окне должен быть один запрос")
                public_cells.add(cell)
            if access_known and request["scope"] in scopes:
                confirmed = self.confirmed(request, today)
                if confirmed:
                    availability, check = confirmed
                    row["status"] = availability["status"]
                    confirmation = {
                        "date": checked_dates(check)[0].isoformat(),
                        "version": check["version"],
                    }
                    if with_scope_and_expiry:
                        until = min(checked_dates(availability)[1], checked_dates(check)[1])
                        confirmation["validUntil"] = until.isoformat()
                    else:
                        confirmation = {"scope": scopes[request["scope"]], **confirmation}
                    row["confirmation"] = confirmation
            rows.append(row)
        return rows

    def confirmed(self, request, today):
        subsystem, window, method = (request[key] for key in ("subsystem", "window", "method"))
        helps = self.rows.get(("helps_with_method", subsystem, method), {})
        key = ("available_in", subsystem, window)
        availability = self.rows.get(key, {})
        check = self.checks.get(key, {}).get(method, {})
        if (helps.get("readiness") != "подтверждена" or availability.get("status") not in AVAILABLE
                or check.get("status") != "пройдена" or check.get("publish") is not True
                or check["scope"] != request["scope"]):
            return None
        if not all(evidence_matches(item, request, today) for item in (availability, check)):
            return None
        if availability["status"] == "частично" and request["scope"] not in availability["capabilities"]:
            return None
        tool = request.get("tool")
        if tool is not None:
            if ("implements_method", tool, method) not in self.rows or tool not in check.get("tools", []):
                return None
        return availability, check


def evidence_matches(evidence, request, today):
    checked, until = checked_dates(evidence)
    return (evidence["version"] == request["version"]
            and set(evidence["access"]) == set(request["access"])
            and checked <= today <= until)
