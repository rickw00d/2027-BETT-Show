"""Isolated, paired 50-pupil tests. Never connect to a classroom on a fixed port."""
import asyncio
from datetime import datetime
import os
from pathlib import Path
import sys

import httpx
from app import main, llm, config, prompts as instructions, safety_model as sm
from app.room import tasks, topics
from tutor_benchmark import local_server, burst, save, summary


async def prime(slot):
    # Put the same unrelated turn in each slot before both arms of every pair.
    url = config.TUTOR_BASE_URL
    resp = await llm.client().post(url + "/chat/completions", headers=llm.tutor_headers(url),
        json={"model":config.TUTOR_MODEL, "id_slot":slot, "max_tokens":1,
              "messages":[{"role":"system","content":instructions.tutor_system("secondary")},
                          {"role":"user","content":f"Count up to {slot+1}."}]})
    resp.raise_for_status()


async def run():
    config.TUTOR_BASE_URL = "http://127.0.0.1:18181/v1"
    config.TUTOR_MODEL = "qwen2.5vl:7b"
    folder = Path("reports") / datetime.now().strftime("safety-ab-%Y%m%d-%H%M%S-%f")
    folder.mkdir(parents=True)
    print(folder, flush=True)
    prompts=[f"{t} {s}? Use at most two short sentences." for t in tasks for s in topics]
    save(folder/"questions.csv", [dict(pupil=f"S{i:02}",question=q) for i,q in enumerate(prompts,1)])
    async with local_server(main.app) as url, httpx.AsyncClient(
            base_url=url, trust_env=False, timeout=None,
            limits=httpx.Limits(max_connections=50,max_keepalive_connections=50)) as client:
        os.environ["BETT_SAFETY_MODEL"]="1"
        await asyncio.gather(*(sm.classify("Explain the seasons.") for _ in range(50)))

        deltas=[]
        for r in range(int(sys.argv[1])):
            stats={}
            for mode in ([0,1] if r%2==0 else [1,0]):
                os.environ["BETT_SAFETY_MODEL"]=str(mode)
                await asyncio.gather(*(prime(i) for i in range(50)))
                before=sm.counts.copy()
                rows=await burst(client,prompts,50)
                meta=dict(pair=r+1,enabled=mode)
                info=summary(rows)
                info.update({k:v-before[k] for k,v in sm.counts.items()})
                save(folder/"students.csv",[meta|row for row in rows])
                save(folder/"summary.csv",[meta|info])
                print(r+1,mode,info["completed"],info["academic"],info["local"],info["unavailable"],info["p95_ttft_s"],flush=True)
                if info["failed"] or info["unavailable"]:
                    raise RuntimeError("Incomplete batch")
                stats[mode]=info["p95_ttft_s"]
            deltas.append(stats[1]-stats[0])
            print("Paired deltas",deltas,flush=True)


async def main_test():
    try:
        await run()
    finally:
        await sm.close()
        await llm.close()


if __name__ == "__main__":
    asyncio.run(main_test())
