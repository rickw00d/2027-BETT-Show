"""Student-side SSE timing against an isolated loopback copy of the real tutor."""
import asyncio
import csv
import json
import math
import platform
import socket
import statistics
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import uvicorn

from app import config, llm, main, safety
from app.room import tasks, topics, room

clock = time.perf_counter


@asynccontextmanager
async def local_server(app):
    # An ephemeral socket avoids changing or restarting a running booth server.
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(
            app, lifespan="off", access_log=False, log_level="error",
            proxy_headers=False, timeout_graceful_shutdown=5))
        task = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            while not server.started:
                if task.done():
                    await task
                    raise RuntimeError("Tutor startup failed")
                await asyncio.sleep(.01)
            yield f"http://127.0.0.1:{sock.getsockname()[1]}"
        finally:
            server.should_exit = True
            await task


async def pupil(client, gate, number, prompt, timeout, level="secondary"):
    row = dict(pupil=f"S{number:02}", status="incomplete", queue_s=None,
               ttft_s=None, complete_s=None, active_at_start=0, tokens=None)
    body = dict(session_id=f"bench-{number}", level=level,
                messages=[dict(role="user", content=prompt)])
    await gate.wait()
    sent = row["_sent"] = clock()
    event = ""
    try:
        async with asyncio.timeout(timeout):
            async with client.stream("POST", "/api/tutor", json=body) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if line.startswith("event:"):
                        event = line[6:].strip()
                    if not line.startswith("data:"):
                        continue
                    now = clock()
                    data = json.loads(line[5:])
                    if event == "start":
                        row.update(queue_s=data["queue_s"], active_at_start=data["active"])
                    elif event in ("token", "replace"):
                        if data["text"] == safety.BLOCKED_REPLY:
                            row["status"] = "blocked"
                            break
                        if data["text"].strip() and row["ttft_s"] is None:
                            row["ttft_s"] = now - sent
                    elif event == "error":
                        row["status"] = "model_error"
                        break
                    elif event == "done":
                        if data.get("safety"):
                            row["status"] = "blocked"
                        elif row["ttft_s"] is not None and row["queue_s"] is not None:
                            row.update(status="ok", complete_s=now-sent, tokens=data["tokens"])
                        break
    except httpx.HTTPStatusError as exc:
        row["status"] = f"http_{exc.response.status_code}"
    except (TimeoutError, httpx.HTTPError, ValueError, KeyError) as exc:
        row["status"] = type(exc).__name__
    row["elapsed_s"] = clock()-sent
    return row


def school_level(number):
    return ("primary", "secondary", "sixth")[(number-1) % 3]


async def burst(client, prompts, limit, *, mixed=False):
    if main.STATS.active_tutor or main.STATS.queued:
        raise RuntimeError("Previous batch still active")
    main.tutor_slots = room.slots = asyncio.Semaphore(limit)
    gate = asyncio.Event()
    timeout = 150 * math.ceil(len(prompts)/limit) + 30
    group = []
    for i, question in enumerate(prompts, 1):
        level = school_level(i) if mixed else "secondary"
        group.append(asyncio.create_task(pupil(client, gate, i, question, timeout, level)))
    await asyncio.sleep(0)
    gate.set()
    rows = await asyncio.gather(*group)
    start = min(r["_sent"] for r in rows)
    for r in rows:
        r["send_offset_s"] = r.pop("_sent") - start
    return rows


def summary(rows):
    good = [r for r in rows if r["status"] == "ok"]
    batch = max(r["send_offset_s"] + r["elapsed_s"] for r in rows)
    result = dict(completed=len(good), failed=len(rows)-len(good),
                  peak_active=max(r["active_at_start"] for r in rows),
                  send_span_s=max(r["send_offset_s"] for r in rows),
                  batch_s=batch, tokens_per_s=sum(r["tokens"] for r in good)/batch)
    for key in ("queue_s", "ttft_s", "complete_s"):
        values = sorted(r[key] for r in good)
        result["mean_"+key] = statistics.mean(values) if values else None
        result["p50_"+key] = statistics.median(values) if values else None
        result["p95_"+key] = values[math.ceil(.95*len(values))-1] if values else None
        result["max_"+key] = values[-1] if values else None
    return result


def save(path, records):
    new = not path.exists()
    with path.open("a", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        if new:
            writer.writeheader()
        for row in records:
            writer.writerow({k: round(v, 6) if isinstance(v, float) else v
                             for k, v in row.items()})


async def run(args):
    base = (args.base_url or config.TUTOR_BASE_URL).rstrip("/")
    url = urlsplit(base)
    if url.hostname not in ("localhost", "127.0.0.1", "::1") or url.scheme not in ("http", "https"):
        raise SystemExit("Use a loopback model endpoint on the test machine.")
    config.TUTOR_BASE_URL = base
    config.TUTOR_MODEL = args.model or config.TUTOR_MODEL
    folder = Path("reports") / datetime.now().strftime("tutor-%Y%m%d-%H%M%S-%f")
    folder.mkdir(parents=True)
    prompts = [f"{tasks[i//10]} {topics[i%10]}? Use at most two short sentences."
               for i in range(args.count)]
    if not args.fresh:
        save(folder/"questions.csv", [dict(pupil=f"S{i:02}", question=q)
                                      for i, q in enumerate(prompts, 1)])
    meta = dict(device=args.device or platform.machine(), model=config.TUTOR_MODEL,
                pupils=args.count, max_tokens=config.MAX_TUTOR_TOKENS)
    print(folder, meta, "Model port:", url.port, flush=True)
    failed = False
    try:
        async with local_server(main.app) as origin, httpx.AsyncClient(
                base_url=origin, timeout=None, trust_env=False,
                limits=httpx.Limits(max_connections=50, max_keepalive_connections=50)) as client:
            warm = (await burst(client, ["What is a right angle? Answer in one sentence."], 1))[0]
            if warm["status"] != "ok":
                raise SystemExit(f"Warm-up failed ({warm['status']}). Check the model name and endpoint.")
            for cycle in range(args.rounds):
                if args.fresh:
                    prompts = [f"{i + cycle * args.count} + {i % 7 + 2}x = {i * 4 + 59}. "
                               "How can I start solving this equation? Give one short hint."
                               for i in range(1, args.count+1)]
                    save(folder/"questions.csv", [dict(round=cycle+1, pupil=f"S{i:02}", level=school_level(i), question=q)
                                                  for i, q in enumerate(prompts, 1)])
                # Rotate which setting runs first to reduce ordering bias.
                offset = cycle % len(args.parallel)
                for limit in args.parallel[offset:] + args.parallel[:offset]:
                    info = dict(**meta, round=cycle+1, parallel=limit)
                    print(f"Round {cycle+1}/{args.rounds}, parallel {limit}", flush=True)
                    rows = await burst(client, prompts, limit, mixed=args.fresh)
                    stats = summary(rows)
                    save(folder/"students.csv", [info | r for r in rows])
                    save(folder/"summary.csv", [info | stats])
                    print({k:round(v,3) if isinstance(v,float) else v for k,v in stats.items()}, flush=True)
                    failed |= bool(stats["failed"])
    finally:
        await llm.close()
    return int(failed)
