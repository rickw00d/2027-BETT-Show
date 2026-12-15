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
    parser.add_argument("--count",type=int,default=28)
    parser.add_argument("--workers",type=int,default=1)
    args=parser.parse_args()
    asyncio.run(benchmark(args.count,args.workers))
