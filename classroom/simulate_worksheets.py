"""Produce separate, seeded synthetic test inputs without touching real photographs."""
import argparse
import csv
import json
from pathlib import Path
import random
import subprocess
from app import maths
from hybrid_benchmark import make_sheets, load_sheets

ROOT = Path(__file__).resolve().parent


def samples(seed):
    rng = random.Random(seed)
    levels = []
    for _ in range(10):
        levels.extend(rng.sample([0, 1, 2], 3))
    for row, level in zip(make_sheets(), levels):
        lines = row["lines"].split(" | ")
        idx = row["wrong_line"]
        before = after = ""
        if idx != "":
            before = lines[idx]
            changes = []
            for i, ch in enumerate(before):
                if not ch.isdigit():
                    continue
                for new in "123456789":
                    candidate = before[:i] + new + before[i+1:]
                    if new != ch and candidate != lines[idx-1]:
                        changes.append(candidate)
            rng.shuffle(changes)
            for after in changes:
                lines[idx] = after
                result = maths.check(lines[0], lines[1:])
                if result and result.error == idx:
                    break
            else:
                raise ValueError("No valid digit substitution")
            row["lines"] = " | ".join(lines)
        yield dict(**row, before=before, after=after, level=level,
                   exposure=round([.74,.49,.28][level]+rng.uniform(-.04,.04),3),
                   scratches=rng.randint(1,3), seed=rng.getrandbits(32))


def generate(seed):
    work = ROOT / "reports" / f"synthetic-{seed}"
    rows = list(samples(seed))
    work.mkdir(parents=True, exist_ok=False)
    (work / "photos").mkdir()
    (work / "synthetic.json").write_text(json.dumps({"seed":seed, "simulated":True}))
    with (work / "truth.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    subprocess.run(["node",str(ROOT/"render_worksheets.cjs")], input=json.dumps(rows),
                   cwd=work, text=True, check=True)
    loaded = load_sheets(work)
    assert len(loaded) == 30 and all(s["photo"] for s in loaded)
    print(work)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed",type=int,default=20271237)
    generate(parser.parse_args().seed)
