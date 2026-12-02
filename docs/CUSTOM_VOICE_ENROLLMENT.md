# ADR 0038 — Versioned reference enrollment and corpus readiness

2026-12-01. Owner authorizes Phase 4A.1 on feature/vieneu-custom-voice, without push/merge or remote compute.

Install only the existing four pinned ONNX enrollment assets through the reviewed bundle manager.
CPU enrollment uses installed SDK 3.8.5, verified local assets/source hashes and numeric bounded JSON.
No pickle, remote code, dependency/model upgrade or reduction in resource guards.

Separate profile, source recording, immutable reference, cached embedding/codes, preview WAV, explicit
Owner production approval and default reference. Additional approved references do not silently replace
the default. Existing project snapshots keep their selected immutable Voice ID/reference version.

Reuse existing jobs/local lock/worker benchmark loop for up to four explicit previews per model load;
commit each receipt before the next sample, finalize valid partial results and preserve recovery artifacts.
No resident worker service or parallel model residency is introduced. CPU support does not imply a GPU
custom-reference implementation. Real human voice validation remains conditional on consented input.

Corpus language metadata is independent from adapter capabilities. Current Turbo synthesis supports vi;
future corpus languages are retained without claiming current synthesis support. Explicit clip listening/
transcript review is version-bound and invalidated by transcript/style/language edits. Dataset readiness
is inventory/review readiness, never training authorization or commercial clearance.

Local startup leaves never-dispatched remote pending slots (zero attempts) intact. They are neither
interrupted local workers nor permission to start remote compute. Other recovery rules remain.

See CUSTOM_VOICE_PHASE4A1_REPORT.md for measured validation and outstanding input/resource gates.