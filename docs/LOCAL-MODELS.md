# Local classifier and handwriting comparison on GB10

These are separate experiments. Keep the live classroom running. Use the same desktop account that owns the fast tutor. Run these commands from `classroom` during a quiet period. Both experiments share the GPU with the classroom. Neither command sends requests to the live classroom or resets its work.

## Safeguarding

The text tutor and typed homework submission use the same screen. Rules take priority. The second layer is opt-in. If enabled, messages outside the academic fast path require an authenticated local classifier. Unavailable or malformed classifications return a fixed help message. No pupil text is written to reports by the classifier.

The test expects the CUDA 13 llama-server shipped with Ollama 0.40.18, its local Qwen3.5 2B weights, and the existing fast tutor on loopback port 18181. See the [recorded results and limits](benchmarks/gb10-b-safety-20261230/).

In a separate terminal, start the classifier on loopback port 18182. Stop it with Ctrl+C after testing.

```bash
ollama pull qwen3.5:2b
mkdir -p .bett
export BETT_SAFETY_KEY_FILE="$PWD/.bett/safety.key"
test -s "$BETT_SAFETY_KEY_FILE" || (umask 077; set -C; .venv/bin/python -c 'import secrets; print(secrets.token_hex(32))' > "$BETT_SAFETY_KEY_FILE")
bash deploy/safety-server.sh
```

In the test terminal, wait for the health response, then run the checks. First launches may require GPU warm-up. The evaluation scripts set the feature flag within their own processes. The main service remains unchanged.

```bash
export BETT_SAFETY_KEY_FILE="$PWD/.bett/safety.key"
export BETT_TUTOR_KEY_FILE="$HOME/.config/bett-classroom/fast-tutor.key"
curl -fsS http://127.0.0.1:18182/health
.venv/bin/python safety_eval.py
.venv/bin/python safety_benchmark.py 4
```

Retests on the validation file are regressions. Reserve new anonymous questions from an independent reviewer before changing the score threshold. Keep the supplied weights for reproduction. Rebuilding them with `train_safety.py` requires NumPy and Node. No training is needed to run the application. For future activation, supply `BETT_SAFETY_MODEL=1` and `BETT_SAFETY_KEY_FILE` to an application process only after ensuring the classifier is available. A service restart clears in-memory classroom work. Arrange a separate deployment window.

## Hybrid handwriting test

Keep the warmed Qwen2.5-VL text tutor. Compare Qwen2.5-VL, Gemma 4 and Qwen3.6 on the same handwritten work using Ollama on loopback port 11434. Do not change the live grader as part of this comparison.

```bash
.venv/bin/python -m pip install -r requirements-hybrid.txt
ollama pull gemma4:26b
ollama pull qwen3.6:35b
.venv/bin/python hybrid_benchmark.py sheets
```

Generate the sheets just once. Print `reports/hybrid/sheets.html` and ask ten writers to copy three exercises each, one exercise per page. Preserve every line, including deliberate errors. Do not write any personal details. Store S01.jpg through S30.jpg under `reports/hybrid/photos`. Convert HEIC first. Correct the local truth file if a volunteer copied something differently.

```bash
.venv/bin/python hybrid_benchmark.py check
.venv/bin/python hybrid_benchmark.py run
```

Run only after checking all 30 photos and three local models. Keep the photographs, transcriptions and HTML review on this machine. Check the generated report and manually review differences. Any detected reasoning disqualifies that run. The benchmark directly calls the model endpoints. It excludes the safeguarding pipeline, browser, Wi-Fi and marking of the tutor's answer quality. The default comparison uses ten simultaneous pupils and 20 photos. No candidate is selected automatically for deployment.

## Reproducible simulation with dim lighting and crossed-out writing

Run from `classroom` with the hybrid dependencies, Node.js and Playwright's Chromium installed. Install the browser locally if needed. These commands use an independent directory. They do not read photographs from `reports/hybrid`.

```bash
npm install --prefix .bett/tools playwright
export NODE_PATH="$PWD/.bett/tools/node_modules"
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.bett/browsers"
.bett/tools/node_modules/.bin/playwright install chromium
.venv/bin/python simulate_worksheets.py --seed 20271237
work=reports/synthetic-20271237
.venv/bin/python hybrid_benchmark.py check --work "$work"
.venv/bin/python hybrid_benchmark.py run --work "$work" --all-mixed
.venv/bin/python synthetic_report.py "$work"
```

Generate once. The renderer refuses to overwrite an existing folder. To compare all three graders in a single session, use the commands above. Alternatively, run the benchmark once per grader with `--graders qwen25`, `--graders gemma4` and `--graders qwen36` in turn. The report builder accepts either layout and expects a single completed result per model. The `--all-mixed` flag measures mixed load even for graders below the transcription threshold. It does not change the pass criteria.

The generator draws glyphs from pen paths, varies slant and stroke width, and adds ruled paper, uneven illumination, sensor noise and one to three crossed-out numbers to the right of the work. Ten writing profiles each supply three images. Each profile appears once at each light level. Brightness values describe JPEG luma, not real lighting in lux. In 20 examples a random digit on the first incorrect line is replaced, keeping that line incorrect. The remaining steps are copied unchanged, so a later line may also be inconsistent. Ten correct controls have no replacement. The `before` and `after` columns in `truth.csv` describe the substitution. The benchmark scores against the altered lines, excluding the crossed-out marks.

Open `comparison/review.html` offline to inspect each image and transcription. The archive `simulation.zip` includes the reference, 30 JPEGs, file hashes, per-request data, summaries and interactive review. If the same model is tested again, keep a separate run directory for each comparison. The mixed phase reuses S01–S20. It measures completion and response time under load, not a second independent transcription sample. Synthetic results must not be used alone to select the production grader.
