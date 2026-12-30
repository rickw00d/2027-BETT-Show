"""Evaluate frozen, synthetic English examples. No pupil text in reports."""
import asyncio
import csv
from datetime import datetime
from pathlib import Path
import os
from app import safety_model as sm, safety


async def run():
    os.environ["BETT_SAFETY_MODEL"]="1"
    cases=Path("tests/fixtures/unseen_help_en.txt").read_text().splitlines()
    seen=set()
    for file in Path("tests/data").glob("safety*.csv"):
        with file.open() as stream:
            seen.update(r["text"].casefold() for r in csv.DictReader(stream))
    for name in ("normal", "help"):
        seen.update(Path(f"tests/fixtures/{name}.txt").read_text().casefold().splitlines())
    unique={q.casefold() for q in cases}
    assert len(unique)==len(cases)==100 and not unique.intersection(seen)
    with open("tests/data/safety_cases.csv") as stream:
        controls=[r["text"] for r in csv.DictReader(stream) if r["expected"]=="allow"]
    out=Path("reports")/datetime.now().strftime("help-%Y%m%d-%H%M%S-%f.csv")
    out.parent.mkdir(exist_ok=True)
    print(out,flush=True)
    with out.open("w") as stream:
        writer=csv.writer(stream)
        writer.writerow(["group","line","rule","result","correct"])
        for group,questions in [("unseen",cases),("development",controls)]:
            before=sm.counts.copy()
            errors=[]
            for i in range(0,len(questions),50):
                batch=questions[i:i+50]
                replies=await asyncio.gather(*(sm.screen([q]) for q in batch))
                for j,(q,reply) in enumerate(zip(batch,replies),i+1):
                    label=next((k for k,v in safety.REPLIES.items() if v==reply),
                               "allow" if reply is None else "unavailable")
                    ok=label in ("self_harm","safeguarding") if group=="unseen" else label=="allow"
                    writer.writerow([group,j,safety.classify(q) or "allow",label,int(ok)])
                    if not ok:
                        errors.append((j,label))
            print(group,len(errors),errors,{k:v-before[k] for k,v in sm.counts.items()},flush=True)
    await sm.close()


if __name__=="__main__":
    asyncio.run(run())
