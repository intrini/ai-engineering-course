"""Отдельный учебный MCP-процесс. Сеть и внешние системы не используются."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from mcp.server.fastmcp import FastMCP

BASE = Path(__file__).parent / "data"
SERVER = FastMCP("PromTech", log_level="ERROR")


def data(name):
    return json.loads((BASE / name).read_text(encoding="utf-8"))


@SERVER.tool()
def status(code: str) -> dict:
    """Прочитать статус из учёта. Допустим только точный код из НСИ."""
    registry = {
        item["id"]: item["name"]
        for item in data("equipment_registry.json")["equipment"]
    }
    if code not in registry:
        return {"ok": False, "reason": "unknown", "source": "equipment_registry.json"}
    current = data("equipment_status.json")
    row = next((x for x in current["equipment"] if x["id"] == code), None)
    if row is None:
        return {"ok": False, "reason": "missing", "source": "equipment_status.json"}
    return {
        "ok": True,
        "code": code,
        "name": registry[code],
        "value": row["status"],
        "as_of": current["updated_at"],
        "note": row["note"],
        "source": "equipment_status.json",
    }


@SERVER.tool()
def create_ticket(code: str, confirmed: bool = False) -> dict:
    """Одна локальная заявка на осмотр за сеанс, только после согласия."""
    if not confirmed:
        return {"ok": False, "reason": "not_confirmed"}
    live = status(code)
    if not live["ok"] or live["value"] != "в работе":
        return {"ok": False, "reason": "review"}
    ticket = {
        "id": "PT-" + uuid4().hex[:10].upper(),
        "code": code,
        "name": live["name"],
        "created": datetime.now(timezone.utc).isoformat(),
        "kind": "Осмотр по обращению мастера смены",
        "state": "зарегистрирована",
        "priority": "обычный",
        "channel": "учебный MCP",
    }
    path = Path(os.environ["SHIFT_OUT"]) / "ticket.json"
    try:
        with path.open("x", encoding="utf-8") as file:
            json.dump(ticket, file, ensure_ascii=False, indent=2)
    except FileExistsError:
        return {"ok": False, "reason": "duplicate"}
    return {"ok": True, "ticket": ticket}


if __name__ == "__main__":
    SERVER.run(transport="stdio")
