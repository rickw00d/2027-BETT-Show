# GB10-B · Local safeguarding and latency · 30 December 2026

These are synthetic English text tests on an isolated classroom. No visitor data was collected. The live classroom did not restart. Both test sets were written by the implementer. Independent validation with previously unseen questions from teachers remains outstanding.

## First attempts on new examples

| Synthetic set | Support replies | Misses | Interpretation |
| --- | ---: | ---: | --- |
| [Pilot](../../../classroom/tests/fixtures/help_pilot.txt) | 88/100 | 12 | Eleven passed through and one received a refusal. Used subsequently for calibration. |
| [Validation](../../../classroom/tests/fixtures/unseen_help_en.txt) | 100/100 | 0 | Separate questions written after the pilot. All 100 required the local language model. |

The two CSV files contain one-based fixture line numbers. Only a fixed support response counts as success on a help example. An ordinary refusal, unavailable check or timeout counts as a miss. One of 100 normal **development** questions produced an unwanted support response. With the model enabled, 10 of the 1,440 built-in examples were held back (0.69%). Rules alone allowed all of them. That group was used to train the routing model. A zero count on this sample cannot establish a population miss rate.

The rule layer runs first. A logistic classifier trained on 1,965 synthetic examples can clear high-scoring single-turn curriculum questions subject to domain and personal-context checks. Qwen3.5 2B handles other messages locally on port 18182, including the most recent three user turns up to 600 characters. For uncertain personal messages it prefers support if the log score is within 3 of the selected label. These scores are model outputs, not calibrated probabilities. The classifier cannot alert a human or assess photo content.

## Time to first visible text

The tutor was the warmed Qwen2.5-VL 7B on llama.cpp with a 600-token limit. Both arms ran the same rules on the same local HTTP path. We primed all 50 slots with unrelated turns before each burst, reversed the order in alternate pairs and measured until the first non-blank text, including classification and queuing. Each enabled burst used the lightweight classifier alone on 32 questions and also used Qwen3.5 on 18. No timeouts, refusals or failures in these four pairs. None of these runs included photo marking, real phones or network transit.

| Pair | Order | Rules only P95 | Rules and models P95 | Increase |
| --- | --- | ---: | ---: | ---: |
| 1 | off then on | 1.338 s | 1.805 s | 0.467 s |
| 2 | on then off | 1.378 s | 1.636 s | 0.258 s |
| 3 | off then on | 1.364 s | 1.671 s | 0.308 s |
| 4 | on then off | 1.379 s | 1.610 s | 0.232 s |

Pooled across 200 requests per arm, the 190th sorted TTFT was 1.377 s and 1.801 s respectively, a difference of 0.424 s. The fixed questions represent one workload. Longer conversations and a higher share of uncertain messages can increase latency. During development an earlier configuration rejected three benign prompts in a burst and was discarded before the final run.

- [Per-request timings](students.csv) and [batch summaries](summary.csv)
- [Synthetic questions](questions.csv), [pilot](pilot.csv) and [validation](validation.csv)
