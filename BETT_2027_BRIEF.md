# BETT 2027 | AI in the classroom

**Teachers decide what pupils receive.** On an MSI EdgeXpert with NVIDIA GB10, a local AI tutor reads a photographed maths exercise. SymPy checks supported linear equations step by step. In teacher review mode, the teacher checks the transcription, edits the feedback and approves the recipients before sharing.

## Three moments to show

1. **Spot the first mistake.** Photograph a worked example. Moving from `2x + 6 = 14` to `2x = 20` changes the solution. The next line, `x = 10`, follows from the previous line but fails the original equation.
2. **Keep the teacher in control.** OpenClaw receives anonymous group counts and suggests a private teaching activity and practice question. Only the teacher can approve and share feedback. The public display shows aggregate figures.
3. **Show the class workload.** Run 30 simulated questions and watch the queue, completion count and throughput. Live browser sessions are counted separately.

## Measured on MSI EdgeXpert

15 December 2026 · NVIDIA GB10 · Ollama qwen2.5vl:7b · One run per setting with the same 30 prompts.

| Parallel requests | Completed | Batch time | Mean queue time | Output tokens/s |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 30/30 | 22.48 s | 9.20 s | 41.6 |
| 2 | 30/30 | 11.80 s | 4.59 s | 73.8 |
| 4 | 30/30 | 7.39 s | 2.52 s | 122.4 |

**All 90 simulated requests completed.** A separate four-worker rehearsal took 11.98 seconds. With a photo submitted during another four-worker run, the photo took 10.61 seconds and the batch took 18.22 seconds. Response length and model loading affect timings.

[Chart data (CSV)](evidence/gb10-classroom.csv) · [Detailed test record](DEVELOPMENT_STATUS.md) · [Demo guide](classroom/DEMO.md)

## Scope of the evidence

- Concurrency refers to application requests. Thirty physical devices and simultaneous GPU decoding were not tested.
- English, Simplified Chinese and Traditional Chinese identified the same error on one typeset example. Handwriting accuracy across pupils remains unmeasured.
- Inference ran locally. A full rehearsal with the external network disconnected is still pending. GPU memory allocation and GPU utilisation are separate measurements.
