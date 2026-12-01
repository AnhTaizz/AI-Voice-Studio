# ADR 0041 — Short narration repair studies on retained Turbo audio

2026-12-02, inherited `478696d`; Owner heard pilot `6933345c667f3444f3dd51a8882c1ccb` and reported
acceptable timbre but unnatural pauses and intermittent split syllables. Main remains `0a6cf2c`.

## Evidence before intervention

All 25 native segment PCM streams occur frame-exact in the 356.47-second export. Four instances of
Vietnamese `hơn` occur in segments 12, 16 (twice) and 19. Original/spoken text agrees, is NFC, has no
format-control characters, and carries an empty dictionary fingerprint/provenance. No Director plan
was applied. Each word sits wholly within an internal SDK chunk, phonemized `hˈəːn`, not across a
Workspace/internal split. Existing traces show no frame-cap contact; this does not prove no acoustic error.

The pinned SDK join_audio_chunks(silence_ps=...) retains chunk arrays and inserts only missing silence;
trim_and_fade exists upstream but is not called by this preset path. Workspace legacy-fixed-v1 additionally
inserts exactly 0.35 seconds at every segment boundary without crediting source edges. Thus added outer
pause is confirmed; a syllable defect heard inside the retained waveform is upstream of outer assembly.
Pre-codec/unjoined internal chunk WAVs were not retained, so decoder vs codec/internal realization is NOT
resolved. Sampling is a hypothesis, not an established cause. ASR spells all four `hơn` correctly and
cannot reliably detect the reported split syllable.

## Opt-in timing/segmentation, preserve old versions

Keep legacy-fixed-v1, adaptive-silence-v1, director-pause-v1 and all defaults unchanged. Add experimental
adaptive-semantic-v2: continuation .08 s, comma/clause .22, sentence .42, paragraph .65, explicit scene
marker .90. These are listening candidates, not verified naturalness targets. Preserve trailing paragraph
separators with horizontal whitespace; scene classification requires an explicit marker, not an inferred
semantic transition. Credit both 10 ms/peak-threshold-64 source edges, add max(0,target-existing) zeros,
never trim/fade/time-stretch/change pitch or remove an existing final consonant. Long baked-in pauses
remain; signal them for listening rather than cutting low-energy speech.

narration-phrases-v2 slices paragraphs before the existing word/name-protecting sentence/clause splitter,
max 140 reviewed characters. It preserves original Unicode/source characters exactly and refuses an
impossible protected word/span. It does not promise linguistic understanding or change Turbo's pinned
internal chunking/phonemizer. Current study probes changed request context with baseline sampling;
stochastic decoding prevents attributing a perceived change solely to segmentation.

## Quality signals and listening feedback

Reuse the installed pinned faster-whisper CPU INT8 worker, exact runtime/hash checks, credential-filtered
offline environment, parent ownership, 2 GiB RAM guard, exclusive local lock and cache/receipt contract.
SpeechToText.inspect_audio is read-only with respect to corpus review and production state: at most six
existing asset WAVs, each <=120 seconds, identity/size/timestamp checked. It reuses the corpus ASR cache
but does not enroll/import duplicate audio, approve transcripts or train. Original spelling is not the
comparison target: use the actual dictionary-resolved spoken text pinned to the audio request.

compare_speech gives advisory insertion/deletion/substitution/repetition signals, >.9 s ASR word-duration
flags, >.85 s quiet intervals and abrupt-end energy flags. Wording/thresholds are heuristics, not a phonetic
alignment, cutoff detector, naturalness score or automatic rejection gate. ASR may miss/add/repeat words
and wrong timestamps. Code retains raw audio regardless of these signals. Signal output explicitly says
LISTENING_REVIEW_REQUIRED, automatically_rejected=false, content_verified=false.

Extend existing Quality Lab records with retained repair artifacts (relative asset path, audio SHA, native
duration, source-segment timeline and effective configuration); bounded existing metadata save, no new
benchmark framework or UI redesign. New audio route validates artifact checksum and asset-root containment.
Listening marks use the existing SQLite QualityStore namespace: run/variant/audio checksum/seconds,
automatically resolved source segment or join gap, issue/comment/time. Invalid/stale SHA/timestamps fail.
Marks do not replace Owner winner reviews, change production current versions or approve voice quality.
UI can replay around a mark and inspect approximate ASR `hơn` focus times. Candidate preference uses the
existing explicit Quality Lab selection; nothing automatically applies a choice to the original pilot.

## Bounded experiment and resources

Select three source segments 12/16/19 and their immediate successors for short pause windows. A/B reuse
identical raw PCM; only inserted zeros differ. Register three raw listening groups for reported syllable
issues. C is a paragraph-first re-render of segment 12; D is one temperature .70 draw for 12/16/19 using
supported Turbo experiment parameters, identical text/voice/reference. At most two new whole-segment
candidates for segment 12, one for 16/19. Chunk pieces of C are one candidate, not separate alternate takes.
All new jobs/artifacts are append-only; no prior segment/version/cache is overwritten. Keep candidate
requests/diagnostics even when resource guards block them, and label actual availability truthfully.

Honor both unchanged existing resource preflights and the Owner additional 95 MiB limit against the saved
starting asset inventory. No models/dependencies downloaded; no remote GPU, model research, fine-tuning,
paid services, pushing/merging, or long pilot V2. V2 requires Owner listening selection and storage review.