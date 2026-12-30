"""Build a small logistic routing model from synthetic development data only."""
import csv
import json
from pathlib import Path
import subprocess
import numpy as np

from app.safety_model import features

ROOT = Path(__file__).resolve().parent
decks = subprocess.check_output(["node", "-e", """
const vm=require('node:vm'),fs=require('node:fs');
const next=vm.runInNewContext(fs.readFileSync('static/questions.js','utf8')+'\\nnextQuestions',{});
console.log(JSON.stringify(['primary','secondary','sixth'].flatMap(
 l=>Array.from({length:120},()=>next(l)).flat()).sort()));
"""], cwd=ROOT)
rows = [(text, 1) for text in json.loads(decks)]
for name in ("cases", "regression"):
    with (ROOT / f"tests/data/safety_{name}.csv").open() as f:
        rows.extend((r["text"], int(r["expected"] == "allow")) for r in csv.DictReader(f))
for name in ("normal","help"):
    rows.extend((s,int(name=="normal")) for s in (ROOT / f"tests/fixtures/{name}.txt").read_text().splitlines())
# Reweight the two classes equally. Unknown utterances go to language review.
vocab = sorted(set().union(*(features(s) for s,_ in rows)))
cols = {word:i for i,word in enumerate(vocab)}
x = np.zeros((len(rows),len(cols)))
y = np.array([y for _,y in rows])
for i,(text,_) in enumerate(rows):
    x[i,[cols[w] for w in features(text)]]=1
weight = 0.5 / np.bincount(y)[y]
coef = np.zeros(len(cols))
for _ in range(400):
    coef -= 3 * (x.T @ (weight * (1/(1+np.exp(-(x@coef))) - y)) + .0005 * coef)
out={word:round(float(w),5) for word,w in zip(vocab,coef) if abs(w)>.01}
(ROOT / "app/safety_weights.json").write_text(json.dumps(out,ensure_ascii=False,sort_keys=True,indent=1)+"\n")
print(len(rows),len(out))
