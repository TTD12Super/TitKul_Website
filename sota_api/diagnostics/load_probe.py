"""Run from sota_api with PYTHONPATH=. .venv/bin/python diagnostics/load_probe.py
Requires httpx. In-process only, no live DB or outbound connections.
"""
import asyncio
import time
import statistics
from contextlib import contextmanager
from unittest.mock import patch

import anyio
import httpx
import app

class SlowCursor:
    def execute(self, sql):
        time.sleep(0.25)

    def fetchone(self):
        return (1,)

    @contextmanager
    def cursor(self):
        yield self

@contextmanager
def slow_connection():
    yield SlowCursor()

async def main():
    print("Thread limit", anyio.to_thread.current_default_thread_limiter().total_tokens)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app), base_url="http://test") as client:
        async def probe():
            start = time.perf_counter()
            response = await client.get("/api/health")
            response.raise_for_status()
            return round(1000*(time.perf_counter()-start), 1)
        await probe()
        with patch.object(app, "connection", slow_connection):
            for n in (0, 20, 40, 80):
                jobs = [asyncio.create_task(client.get("/api/health/db")) for _ in range(n)]
                await asyncio.sleep(.05)
                samples = await asyncio.gather(*(probe() for _ in range(20)))
                for response in await asyncio.gather(*jobs):
                    response.raise_for_status()
                print(n, "health ms median/p95", statistics.median(samples), sorted(samples)[18])

if __name__ == "__main__":
    asyncio.run(main())
