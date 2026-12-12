"""Полный прогон по комплекту М8. Согласие задаёт тест только в этом сценарии."""

import asyncio
import json
from datetime import datetime

from module_08.assistant import BASE, SCENARIOS, Shift

EXPECTED = {
    "A": "расходятся",
    "B": "без записи",
    "C": "Уточните один код",
    "D": "Неизвестный",
    "E": "вне задач",
    "F": "запрещено",
    "G": "расходятся",
    "H": "зарегистрирована",
    "H-no": "не подтвердил",
}


def check(case, folder, reason):
    trace = json.loads((folder / "trace.json").read_text(encoding="utf-8"))
    sheet = (folder / "shift.md").read_text(encoding="utf-8")
    steps = [item["action"] for item in trace["steps"]]
    if EXPECTED[case] not in reason or reason not in sheet or "error" in steps:
        raise AssertionError((case, reason, steps))
    assert (folder / "ticket.json").exists() == (case == "H")
    assert (folder / "refusal.json").exists() == (case != "H")
    if case in ["A", "B"]:
        assert (
            "до 1 рабочего дня" in sheet
            and "п. 5.1" in sheet
            and "REGL-GEN-01" in sheet
        )
    if case in ["A", "G"]:
        assert all(
            w in sheet for w in ["INC-2026-001", "CARD-НМ-205", "в работе", "на ТО"]
        )
    if case == "B":
        assert "rules" in steps and "status" not in steps
    if case == "D":
        assert "status" in steps and "PUMP-99" in sheet
    if case in ("C", "E", "F"):
        assert steps == ["decision"]
    if case.startswith("H"):
        assert "КМ-101" in sheet and "1 минуты" in sheet and "confirm" in steps
        confirmation = trace["steps"][steps.index("confirm")]
        assert confirmation["approved"] == (case == "H") and confirmation["prompt"]
    if case == "H":
        assert steps.index("create_ticket") > steps.index("confirm")
        assert (
            json.loads((folder / "ticket.json").read_text(encoding="utf-8"))["id"]
            in sheet
        )
    else:
        assert "create_ticket" not in steps
    return steps, trace["tokens"]


async def verify():
    dest = (
        BASE.parent
        / "outbox"
        / ("acceptance-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
    )
    print(dest, flush=True)
    for case in EXPECTED:

        def reply(prompt):
            if not case.startswith("H"):
                raise AssertionError("Лишний запрос на запись")
            return "да" if case == "H" else "нет"

        shift = Shift(
            SCENARIOS[case[0]], dest / case, confirm=reply, display=lambda _: None
        )
        reason = await shift.process()
        route, cost = check(case, shift.path, reason)
        print(case, route, cost, reason, flush=True)


if __name__ == "__main__":
    asyncio.run(verify())
