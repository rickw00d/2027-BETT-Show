import asyncio
import unittest
from unittest.mock import patch

import httpx

import tutor_benchmark as bench


class TimingTest(unittest.IsolatedAsyncioTestCase):
    async def test_parallel_limits_and_timings(self):
        async def simulate(*args, **kwargs):
            yield {"type": "reasoning", "text": "hidden"}
            yield {"type": "content", "text": " "}
            await asyncio.sleep(.025)
            yield {"type": "content", "text": "hello"}
            await asyncio.sleep(.02)
            yield {"type": "usage", "completion_tokens": 3}

        self.addCleanup(setattr, bench.main, "tutor_slots", bench.main.tutor_slots)
        self.addCleanup(setattr, bench.room, "slots", bench.room.slots)
        with patch.object(bench.llm, "stream_chat", simulate):
            async with bench.local_server(bench.main.app) as url, httpx.AsyncClient(
                    base_url=url, trust_env=False) as client:
                for limit in (1, 4, 30):
                    rows = await bench.burst(client, ["Question?"]*30, limit)
                    stats = bench.summary(rows)
                    self.assertEqual(stats["completed"], 30)
                    self.assertLessEqual(stats["peak_active"], limit)
                    self.assertEqual(len({r["pupil"] for r in rows}), 30)
                    for r in rows:
                        self.assertGreater(r["ttft_s"], r["queue_s"] + .015)
                        self.assertGreater(r["complete_s"], r["ttft_s"] + .01)
                    if limit == 1:
                        self.assertGreater(stats["max_queue_s"], .6)

    async def test_error_timeout_and_missing_done(self):
        async def respond(request):
            if b'SLOW' in request.content:
                await asyncio.sleep(.5)
            data = 'event: error\ndata: {}\n\n' if b'FAIL' in request.content else ''
            return httpx.Response(200, text=data)

        self.addCleanup(setattr, bench.main, "tutor_slots", bench.main.tutor_slots)
        self.addCleanup(setattr, bench.room, "slots", bench.room.slots)
        original = bench.pupil
        async def short_timeout(client, gate, number, prompt, timeout, level):
            return await original(client, gate, number, prompt, .05, level)

        async with httpx.AsyncClient(base_url="http://test", transport=httpx.MockTransport(respond)) as c:
            with patch.object(bench, "pupil", short_timeout):
                rows = await bench.burst(c, ["SLOW","FAIL","EMPTY"], 3)
        self.assertEqual([r["status"] for r in rows], ["TimeoutError","model_error","incomplete"])
        self.assertIsNone(bench.summary(rows)["mean_complete_s"])
        self.assertEqual(bench.summary(rows)["failed"], 3)
