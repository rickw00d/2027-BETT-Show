# BETT 2027 | AI in the classroom

**Teachers decide what pupils receive.** On an MSI EdgeXpert with NVIDIA GB10, a local AI tutor reads a photographed maths exercise. SymPy checks supported linear equations step by step. In teacher review mode, the teacher checks the transcription, edits the feedback and approves the recipients before sharing.

## Three moments to show

1. **Spot the first mistake.** Photograph a worked example. Moving from `2x + 6 = 14` to `2x = 20` changes the solution. The next line, `x = 10`, follows from the previous line but fails the original equation.
2. **Keep the teacher in control.** OpenClaw receives anonymous group counts and suggests a private teaching activity and practice question. Only the teacher can approve and share feedback. The public display shows aggregate figures.
3. **Show the class workload.** Set **Simulated students** to 50 and run the classroom simulation to show the queue, completion count and throughput. Live browser sessions are counted separately. This background-worker demonstration is distinct from the simultaneous HTTP benchmark below.

## Measured on MSI EdgeXpert

### Latest result: 50 simultaneous text requests

**50/50 replies completed | 1.72 s P95 time to first text | 10.08 s whole batch**

On a single MSI EdgeXpert, all 50 simulated pupils began receiving text within 1.73 seconds. With the pre-warmed llama.cpp tutor, the P95 time to first text fell from 31.81 to 1.72 seconds, and all 50 responses were complete within 10.08 seconds.

28 December 2026 · MSI EdgeXpert GB10-B · qwen2.5vl:7b · Same 50 fixed questions and 600-token output limit.

| Text inference runtime | Successful replies | First text P95 | Slowest first text | Whole batch |
| --- | ---: | ---: | ---: | ---: |
| Standard Ollama | 50/50 | 31.81 s | 33.26 s | 34.81 s |
| Pre-warmed llama.cpp | 50/50 | 1.72 s | 1.73 s | 10.08 s |

Three additional mixed-level test rounds each completed 50/50 replies, with P95 first text ranging from 1.25 to 1.82 seconds.

[Raw benchmark CSVs](docs/benchmarks/gb10-b-20261228/) · [Test conditions and acceptance criteria](INSTALL.md#benchmark-acceptance) · [Benchmark procedure](BENCHMARK.md)

These are local HTTP text measurements after warm-up. The first-text result measures when a reply starts, not when it finishes. It excludes visitor Wi-Fi, physical phones, start-up and photo marking. An unprimed run recorded 13.40 s P95; wait for the 50 tutor slots to be ready before admitting visitors.

### Historical reference: 30-request classroom simulation

15 December 2026 · NVIDIA GB10 · Ollama qwen2.5vl:7b · One run per setting with the same 30 prompts.

| Parallel requests | Completed | Batch time | Mean queue time | Output tokens/s |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 30/30 | 22.48 s | 9.20 s | 41.6 |
| 2 | 30/30 | 11.80 s | 4.59 s | 73.8 |
| 4 | 30/30 | 7.39 s | 2.52 s | 122.4 |

**All 90 simulated requests completed.** A separate four-worker rehearsal took 11.98 seconds. With a photo submitted during another four-worker run, the photo took 10.61 seconds and the batch took 18.22 seconds. Response length and model loading affect timings.

[Historical chart data (CSV)](evidence/gb10-classroom.csv) · [Detailed test record](DEVELOPMENT_STATUS.md) · [Demo guide](classroom/DEMO.md)

## Scope of the evidence

- Concurrency refers to simulated application requests. Fifty physical devices and simultaneous GPU decoding were not tested. The 28 December text benchmark is not a photo-marking or answer-quality benchmark.
- English, Simplified Chinese and Traditional Chinese identified the same error on one typeset example. Handwriting accuracy across pupils remains unmeasured.
- Inference ran locally. A full rehearsal with the external network disconnected is still pending. GPU memory allocation and GPU utilisation are separate measurements.
