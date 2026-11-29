# Benchmark and quality protocol

The initial sample is a technical integration smoke test, not a quality leaderboard. Human listening and
content correctness remain unapproved. Actual metrics and artifact paths live in EXECUTION_REPORT and the
generated manifest; do not reuse upstream performance claims as measurements on this machine.

For each run record: corpus/version, original/spoken text hashes and dictionary revisions, voice/reference
fingerprint, engine/runtime/model revision, provider/device, parameters/seed, OS/Python/package versions,
available RAM/VRAM, model load time, inference time, total wall time, sampled child peak RSS, audio duration,
RTF, output format/sample rate/hash, estimated and actual provider fee with uncertainty.

RTF = inference seconds / generated audio seconds. Cold-load and process overhead are reported separately.
Cache hits are not inference speed measurements; original generation metrics are nested separately.
Aggregate worker-tree RSS is sampled every 50 ms and may miss brief peaks. The actual inference worker also reports its operating-system peak RSS. GPU usage is false for this CPU path.
No energy or hardware depreciation cost is estimated. Provider fee is zero locally.

Phase 4 corpus should include plain Vietnamese, names/anime terms, foreign words, acronyms, dates, numbers,
units, punctuation, dialogue, mixed-language passages, short utterances and long sentences. Keep reference
transcripts for ASR comparison but assess omissions, repetition, additions and ordering with human review.
ASR errors are confounded with TTS errors; compare multiple signals and never treat ASR as ground truth.

Measure clipping, unusual silence, trailing cutoff, RMS/loudness variation and timbre shifts on known-error
fixtures; pair objective measures with blinded listening ratings for pronunciation, naturalness, identity
and editorial usefulness. Initially allow zero automatic retries. A future bounded retry policy must specify
attempt count, permitted parameter changes, preserved approved segments and review on exhaustion.

Before/after fine-tuning must use the same held-out corpus, voice references, output settings and compute
conditions. Reject regressions or retain rollback. Phase 3 must already include a real 5–10 minute pilot;
Phase 8 expands to 30–60+ minutes with interruption/restart and approved-segment checksum checks.
