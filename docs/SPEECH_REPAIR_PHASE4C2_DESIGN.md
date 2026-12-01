# ADR 0042 — Complete existing speech candidates and explicit segment replacement

2026-12-02, inherits `8a271e9`; canonical main stays `0a6cf2c`. Owner authorizes local repair on Turbo
segments 12/16/19, using existing partial WAVs, frozen text/voice/reference and unchanged guards.

## Candidate completion and evidence

Validate the two retained C12 WAVs against native manifest SHA/format/duration. Generate only the missing
26-character final piece after actual RAM >=2 GiB; preserve successful pieces and receipts. Assemble the
complete C candidate using the already proposed semantic policy and register a native job with explicit
composed-artifact/source-job provenance. This is local artifact finalization, not a model/security bypass;
no prior cache entry is replaced and no production current audio changes. The C candidate includes
previously generated pieces, so cumulative inference metrics and newly spent inference are separate.

After segment 12 is complete, generate its full-text temperature .70 draw, then 16 and 19 while the
existing 64 MiB/storage and 2 GiB/model guards permit. Baseline .80 vs .70 changes temperature only;
normalized phoneme chunks, top_k/top_p/frame cap/repetition penalty and reference remain pinned. C mixes
new stochastic draws with its proposed assembly and is not an isolated sampling or segmentation proof.
At most three listening versions including baseline in a group; no automatic retries, ranking or winner.

The pinned public infer API returns post-codec waveform only. Acoustic codes are private local variables,
_decode_codes is private and no supported return_codes API is present. Do not monkey-patch SDK/loader or
turn off guards to attribute a syllable defect. A single-chunk missing-piece render is observed before
outer chunk assembly; original pre-codec codes were not retained. The existing adapter sets babble_retries
zero. Waveform variability on identical phonemes is not proof that the Owner's symptom is random or fixed.

## Narrow workflow completion

Reuse QualityStore, durable StudioTasks, native generation jobs, Workspace versions, existing export and
Quality Lab. speech_repair_generate reserves a native job in its source-bound group before running,
reuses a completed candidate, and explicitly retries the same job only on a new Owner request within the
existing native retry cap. The selected trial is baseline-repeat or one supported temperature/repetition
change. Frozen source hashes, voice/reference and baseline parameters must still match. No new engine,
model installation, benchmark framework or frontend redesign.

The existing listening choice remains separate from applying it. apply-repair requires a completed native
candidate, matching listening-artifact/job SHA, explicit listening_approved and an actual Owner preference
for that variant. It verifies source hashes again under the project lock and compare-and-swaps current
audio SHA. select_audio_version validates exact spoken text and model/voice/reference snapshot, appends
rather than replaces versions, resets segment review, preserves all other segments/text and marks export
stale. Old exports are immutable; later explicit export recalculates all segment offsets and SRT. Export
parameters now retain the selected native request's parameters. No implicit export of pilot V2.

History adds an explicit restore action for an existing version of the same exact segment. Old-text,
stale-hash, incompatible model/reference and invalid audio are rejected. Restoration changes only current
selection; all native WAVs, attempts, versions and previous exports remain. Production approval is not
inferred from technical QC, Whisper, candidate generation or a listening preference.

## Routes and UI

POST quality/runs/{key}/repair-candidate submits the existing task executor; no inference in the browser.
POST quality/runs/{key}/apply-repair selects only the chosen source segment, without exporting.
POST projects/{key}/segments/{id}/select-version restores a retained native version after explicit action.
All use the existing local mutation authorization. UI appends new candidate labels without reshuffling
existing blind order; choosing, applying and exporting remain distinct. Regression/browser fixtures are
synthetic local tones and never count as real Turbo or Owner listening approval.

Keep the six existing pause A/B WAVs and all defaults. Do not prepare pilot V2 until Owner chooses pause
and candidate and storage preflight permits. Preserve source junction, staging, credentials and databases;
no remote GPU, fine-tuning, model research, paid compute, push or merge. See the execution report for
actual success/limitations; resource availability is measured, never inferred from Owner's intention.