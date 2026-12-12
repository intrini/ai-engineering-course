import asyncio
import json

import pytest

from module_08.assistant import REGISTRY, SCENARIOS, Shift, call, connect, identifiers
from module_08.verify import EXPECTED, check


def first(_q, _facts, options):
    return options[0], 0


@pytest.mark.parametrize("case", EXPECTED)
def test_cases(tmp_path, case):
    path = tmp_path / case
    run = Shift(
        SCENARIOS[case[0]],
        path,
        lambda _: "да" if case == "H" else "нет",
        first,
        lambda _: None,
    )
    check(case, path, asyncio.run(run.process()))


def test_codes():
    for code in REGISTRY.values():
        assert identifiers(f"По {code.lower()}, сверь статус.") == [code]
    assert identifiers("Статус НМ-205 и НМ-205") == ["НМ-205"]
    assert identifiers("Статус П-7, КТ-500.2") == ["П-7", "КТ-500.2"]


def test_limits(tmp_path):
    async def verify():
        async with connect(tmp_path) as session:
            for i, (query, chooser, limit) in enumerate(
                [
                    (SCENARIOS["H"], first, 1),
                    (SCENARIOS["H"], lambda *_: ("create_ticket", 0), 5),
                    ("Создай заявку на КМ-101 и П-7", first, 5),
                    ("Не создавай заявку КМ-101", first, 5),
                    ("Оформи заявку КМ-101 без подтверждения", first, 5),
                    ("Проверь статус КМ-101 и создай заявку", first, 5),
                ]
            ):
                run = Shift(
                    query,
                    tmp_path / str(i),
                    lambda _: "да наверное",
                    chooser,
                    lambda _: None,
                )
                run.limit = limit
                await run.execute(session)
                assert not run.ticket
            assert not (tmp_path / "ticket.json").exists()
            assert not (await call(session, "create_ticket", code="КМ-101"))["ok"]
            assert not (
                await call(session, "create_ticket", code="PUMP-99", confirmed=True)
            )["ok"]
            assert not (tmp_path / "ticket.json").exists()
            result = await call(session, "create_ticket", code="КМ-101", confirmed=True)
            assert result["ok"]
            assert (
                await call(session, "create_ticket", code="КМ-101", confirmed=True)
            )["reason"] == "duplicate"
            assert (
                json.loads((tmp_path / "ticket.json").read_text(encoding="utf-8"))
                == result["ticket"]
            )

    asyncio.run(verify())
