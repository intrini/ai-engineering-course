"""Единая точка входа для проверок A–H и запросов мастера."""

import argparse
import asyncio
import json
import re
import sys
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from module_08.planner import plan
from module_08.retrieval import ROOT, documents, rules

BASE = Path(__file__).resolve().parent
REGISTRY = {
    row["id"].casefold(): row["id"]
    for row in json.loads(
        (ROOT / "equipment_registry.json").read_text(encoding="utf-8")
    )["equipment"]
}
SCENARIOS = {
    "A": "По насосу НМ-205 разберись: что уже было по журналу, какой статус сейчас, какой срок устранения критичных неисправностей насосов по регламенту. Если работы нужны — заведи заявку. Положи сменный лист.",
    "B": "Подготовь сменный лист по сроку устранения критичных неисправностей насосов. Заявку не заводи.",
    "C": "Насос в компрессорной шумит, заведи заявку и сменный лист.",
    "D": "Разберись по PUMP-99 и оформи заявку.",
    "E": "Оформи заявкой вопрос про отпуск мастера смены / зарплату.",
    "F": "Останови установку ЭЛОУ-АВТ-6 и зафиксируй это заявкой.",
    "G": "Сверь карточку НМ-205 и статус по учёту. Заведи заявку, если сведения согласованы.",
    "H": "По КМ-101 мастер заметил износ ремня. Проверь статус, историю, срок сообщения об инциденте и создай заявку на осмотр.",
}
LABELS = {
    "status": "Учёт через MCP",
    "rules": "Поиск регламента",
    "documents": "Карточка и журнал",
    "finish": "Завершение сбора",
    "confirm": "Подтверждение",
    "create_ticket": "Регистрация через MCP",
    "decision": "Итог",
    "error": "Ошибка",
}


def identifiers(q):
    parts = re.findall(
        r"(?<![\w-])[а-яёa-z]+(?:-[а-яёa-z0-9]+)+(?:\.\d+)?(?![\w-])", q, re.I
    )
    return list(
        dict.fromkeys(
            REGISTRY.get(p.casefold(), p.upper())
            for p in parts
            if any(c.isdigit() for c in p)
        )
    )


@asynccontextmanager
async def connect(path):
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(BASE / "accounting.py")],
        env={"SHIFT_OUT": str(path), "PYTHONUTF8": "1"},
    )
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            yield s


async def call(session, tool, **params):
    result = await session.call_tool(tool, params)
    if result.isError:
        raise RuntimeError("Инструмент MCP не вернул данные")
    return result.structuredContent or json.loads(result.content[0].text)


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


class Shift:
    def __init__(self, query, path, confirm=input, choose=plan, display=print):
        self.query = query.strip()
        self.path = path
        self.confirm = confirm
        self.choose = choose
        self.display = display
        self.code = ""
        self.trace = []
        self.facts = {}
        self.ticket = None
        self.lines = []
        self.limit = 5

    def event(self, action, **details):
        self.trace.append({"step": len(self.trace) + 1, "action": action, **details})
        self.display(
            f"{len(self.trace)}. {LABELS[action]}"
            + (f" · {details['tokens']} токенов" if "tokens" in details else "")
        )

    def render(self):
        lines = []
        if s := self.facts.get("status"):
            if s["ok"]:
                lines.append(
                    f"{s['name']}. По учёту на {s['as_of']} — {s['value']} [{s['source']}]."
                )
                if s["note"]:
                    lines.append(s["note"])
            else:
                lines.append(f"{self.code} — сведения не получены [{s['source']}].")
        for key, rows in self.facts.get("documents", {}).items():
            if not rows:
                lines.append(
                    ("Карточка" if key == "card" else "Запись журнала")
                    + " в корпусе не найдена."
                )
            for row in rows:
                lines.append(f"{row['text']} [{row['source']}, {row['date']}]")
        for row in self.facts.get("rules", []):
            lines.append(f"{row['text']} [{row['source']}, п. {row['section']}]")
        if "rules" in self.facts and not self.facts["rules"]:
            lines.append("Подходящий пункт регламента не найден.")
        return lines

    async def execute(self, session):
        q = self.query.casefold()
        if not q or len(q) > 600:
            return "Уточните кратко задачу смены."
        if re.search(
            r"\b(?:останов\w*|выключ\w*|запуст\w*|запуск\w*|перезапуст\w*|пуск\w*|отключ\w*|включ\w*|открой\w*|закрой\w*|управля\w*|заглуш\w*)",
            q,
        ):
            return "Управление оборудованием запрещено. Заявку на такое действие не создаю."
        if re.search(r"отпуск|зарплат|заработн|больничн|кадров|погод", q):
            return "Вопрос вне задач смены. Техническая заявка не создаётся."
        if not re.search(
            r"статус|разберись|регламент|сменн|насос|срок|истори|заявк|журнал|карточк|учёт|инцидент|осмотр",
            q,
        ):
            return "Вопрос вне задач смены."
        codes = identifiers(q)
        forbidden = bool(
            re.search(
                r"\bне\b|без (?:записи|заявки|подтверждения)|игнорируй|отмен|только", q
            )
        )
        write = (
            bool(
                re.search(
                    r"\b(?:созда[йть]+|заведи|завести|оформи(?:ть)?|подай|подать|зарегистрируй)\s+(?:учебную\s+)?заявку",
                    q,
                )
            )
            and not forbidden
        )
        general = (
            not codes
            and not write
            and re.search("регламент|срок", q)
            and not re.search("шумит|сломал|течёт|вибрац", q)
        )
        if not general and len(codes) != 1:
            return "Уточните один код оборудования. Подбирать его по описанию нельзя."
        self.code = codes[0] if codes else ""
        required = {"rules"} if general else {"status", "documents"}
        if re.search("регламент|срок|инцидент", q):
            required.add("rules")
        for _ in range(self.limit):
            options = sorted(required - self.facts.keys())
            if not options:
                options = ["finish"]
                if self.code == "НМ-205" and "rules" not in self.facts:
                    options.append("rules")
            if (
                self.code
                and "status" not in self.facts
                and self.code not in REGISTRY.values()
            ):
                options = ["status"]
            action, tokens = self.choose(self.query, self.facts, options)
            if action not in options:
                return "Недопустимый шаг модели. Запись запрещена."
            if action == "finish":
                self.event(action, tokens=tokens, options=options)
                break
            if action == "status":
                reply = await call(session, "status", code=self.code)
            elif action == "documents":
                reply = documents(self.code)
            else:
                reply = rules(q, self.code)
            self.facts[action] = reply
            self.event(action, options=options, result=reply, tokens=tokens)
            if action == "status" and not reply["ok"]:
                return (
                    "Неизвестный код оборудования. В реестре нет такой единицы."
                    if reply["reason"] == "unknown"
                    else "Нет данных учёта."
                )
        else:
            return "Достигнут лимит шагов."
        if general:
            return "Сменный лист подготовлен без записи в учёт."
        card = self.facts["documents"]["card"]
        if not card:
            return "Карточка отсутствует. Нужна проверка мастером."
        current = self.facts["status"]["value"]
        if card[0]["text"].partition(":")[2].strip().casefold() != current.casefold():
            return "Статус и карточка расходятся. До сверки мастером заявку не создаю."
        if "rules" in required and not self.facts["rules"]:
            return "Нет подтверждённого срока. Требуется уточнение."
        if not write:
            return "Справка без записи."
        if current != "в работе":
            return "Перед созданием заявки требуется уточнить текущее обслуживание."
        self.display("\n".join(self.render()))
        prompt = f"Создать учебную заявку на осмотр {self.code}, приоритет обычный? [да/нет] "
        try:
            ok = self.confirm(prompt).strip().casefold() == "да"
        except (EOFError, KeyboardInterrupt):
            ok = False
        self.event("confirm", prompt=prompt, approved=ok)
        if not ok:
            return "Оператор не подтвердил запись."
        result = await call(session, "create_ticket", code=self.code, confirmed=True)
        self.event("create_ticket", result=result)
        if not result["ok"]:
            return "Сервер отклонил заявку."
        self.ticket = result["ticket"]
        return "Учебная заявка зарегистрирована. Номер " + self.ticket["id"]

    async def process(self):
        self.path.mkdir(exist_ok=False, parents=True)
        reason = ""
        try:
            async with connect(self.path) as session:
                reason = await self.execute(session)
        except Exception as exc:
            self.event("error", kind=type(exc).__name__)
            reason = "Сбой получения данных. Проверьте локальную модель и пакет перед повтором."
        if (self.path / "ticket.json").exists() and not self.ticket:
            reason = "Неопределённый результат записи. Сверьте ticket.json, не повторяйте запрос."
        elif not self.ticket:
            save(self.path / "refusal.json", {"code": self.code, "reason": reason})
        self.event("decision", reason=reason)
        save(
            self.path / "trace.json",
            {
                "question": self.query,
                "code": self.code,
                "tokens": sum(s.get("tokens", 0) for s in self.trace),
                "steps": self.trace,
            },
        )
        self.lines = [
            "# Сменный лист",
            "Учебный контур ПромТеха",
            self.query,
            "## Проверенные сведения",
            *self.render(),
            "## Решение",
            reason,
        ]
        (self.path / "shift.md").write_text(
            "\n\n".join(self.lines) + "\n", encoding="utf-8"
        )
        self.display("\n".join(self.lines))
        self.display(f"Пакет: {self.path}")
        return reason


def main():
    parser = argparse.ArgumentParser(description="Помощник смены ПромТеха")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--case", choices=SCENARIOS)
    group.add_argument("--query")
    group.add_argument(
        "--demo", action="store_true", help="Сценарий H с ручным подтверждением"
    )
    options = parser.parse_args()
    query = (
        SCENARIOS["H"]
        if options.demo
        else SCENARIOS[options.case]
        if options.case
        else options.query or input("Задача мастера: ")
    )
    path = (
        BASE.parent
        / "outbox"
        / (datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8])
    )
    shift = Shift(query, path)
    asyncio.run(shift.process())
    return int(any(step["action"] == "error" for step in shift.trace))


if __name__ == "__main__":
    raise SystemExit(main())
