"""Isolated classroom run, real model calls, timings only. Run on an idle machine."""
import argparse
import asyncio
import csv
from datetime import datetime
from pathlib import Path

from app import config, llm
from app.room import Run, room, simulate


async def benchmark(count, workers):
    room.slots = asyncio.Semaphore(config.MAX_TUTOR_GENERATIONS)
    try:
        limits = await simulate(Run(count=count,workers=workers))
        await room.task
        filename = Path("reports") / datetime.now().strftime("class-%Y%m%d-%H%M%S.csv")
        filename.parent.mkdir(exist_ok=True)
        with filename.open("x",newline="",encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["device","model","workers","request","status","wait_s","model_request_s","elapsed_s","completion_tokens"])
            for i,j in enumerate(room.jobs,1):
                writer.writerow([config.DEVICE_NAME,config.TUTOR_MODEL,limits["workers"],i,j["status"],
                                 j.get("wait_s"),j.get("seconds"),j.get("elapsed_s"),j.get("tokens")])
        print(filename,limits,room.metrics())
        if room.metrics()["failed"]:
            raise SystemExit(1)
    finally:
        await room.stop()
        await llm.close()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--count",type=int,default=30)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--workers",type=int,default=1)
    mode.add_argument("--parallel", type=int, nargs="+", choices=range(1,51),
                      metavar="N", help="Simultaneous tutor test, one or more application limits (1-50)")
    parser.add_argument("--fresh", action="store_true", help="Use different maths questions each round across three school levels")
    parser.add_argument("--rounds", type=int, default=1, help="Rounds per limit in --parallel mode")
    parser.add_argument("--model", help="English tutor model for --parallel")
    parser.add_argument("--device", help="Device label for --parallel")
    parser.add_argument("--base-url", help="Local OpenAI-compatible model endpoint for --parallel")
    args=parser.parse_args()
    if args.parallel:
        if not 1 <= args.count <= 50 or max(args.parallel) > args.count or args.rounds < 1:
            parser.error("Require 1 <= parallel <= count <= 50 and rounds >= 1")
        if len(set(args.parallel)) != len(args.parallel):
            parser.error("Duplicate parallel limit")
        from tutor_benchmark import run
        raise SystemExit(asyncio.run(run(args)))
    if args.fresh or args.rounds != 1 or args.model or args.device or args.base_url:
        parser.error("Use --parallel for live tutor options")
    asyncio.run(benchmark(args.count,args.workers))
