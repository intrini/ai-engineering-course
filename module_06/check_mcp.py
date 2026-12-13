"""Интеграционная проверка MCP на временной копии серверных данных."""

import asyncio
import json
import shutil
import sys
import tempfile
from pathlib import Path
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


async def main():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "module_06"
        shutil.copytree(Path(__file__).parent, base)
        params = StdioServerParameters(
            command=sys.executable, args=["-B", str(base / "mcp_server_basic.py")]
        )
        async with (
            stdio_client(params) as (read, write),
            ClientSession(read, write) as session,
        ):
            await session.initialize()
            print([t.name for t in (await session.list_tools()).tools])

            async def call(name, **args):
                response = await session.call_tool(name, args)
                assert not response.is_error
                return json.loads(response.content[0].text)

            status = "get_equipment_status"
            create = "create_incident"
            assert (await call(status, equipment_id="CONV-09"))["ok"]
            assert not (await call(status, equipment_id="BAD"))["ok"]
            args = dict(equipment_id="PUMP-07", description="Тест", priority="medium")
            assert not (await call(create, **args))["ok"]
            args["role"] = "engineer"
            first, second = [await call(create, **args) for _ in range(2)]
            assert first["incident"]["id"] != second["incident"]["id"]
            args["priority"] = "urgent!"
            assert not (await call(create, **args))["ok"]
            flag = base / "data/simulate_outage.flag"
            flag.write_text("1")
            assert not (await call(status, equipment_id="CONV-09"))["ok"]
            flag.unlink()
            assert (await call(status, equipment_id="CONV-09"))["ok"]
            print("MCP stdio OK, 8 calls")


if __name__ == "__main__":
    asyncio.run(main())
