# Requirements and traceability

Status: implemented = code exists; verified = evidence recorded; planned = no implementation claim.

| Requirement | Phase / implementation boundary | Verification |
|---|---|---|
| Independent Git repo; external E assets | 0: source, assets and environments separated | Git top-level and inventory evidence |
| Local/free-first; no paid fallback | 1A: only local CPU provider registered | Unsupported `modal` request rejected before job creation |
| Engine/provider separation | 0/1A: independent Protocols and local executor | Mock and Nano use the same service/provider |
| Capabilities and pinned identities | 1A: typed manifest, immutable registry IDs | Parameter/revision tests, preset hash check |
| Model registry / storage guards | 1A: reviewed allowlist, revision, bytes, hashes | Disk-limit tests; bundle verification |
| Unified voice library | 1A: 11 preset records + test tone, search/favorite/version fields | SQLite reopen/search tests; UI dropdown |
| Preview generation | 1A: one request → WAV, metrics, manifest, scripts, QC | Mock E2E and real ONNX integration |
| Text import / cache / history | 1A: UTF-8 text file, hash-checked cache, persisted jobs | E2E, corruption, seed, failure tests |
| Segment edit/approve/regenerate/resume/batch | 3: planned; no approval model in 1A | Must preserve approved artifact hashes across edits/restart |
| Global/channel/project pronunciation | 3/7: planned; original/spoken contracts fixed now | Precedence/project override and original preservation fixtures |
| Clone / dataset prep / fine-tune | 5/6: planned, disabled in adapter | Consent, validation, checkpoint-resume and rollback tests |
| Channel profiles / Voice Director | 7: planned | Voice/model/speed/dictionary/style/output/compute round trip |
| QC content, silence, clipping, cutoff, timbre | 4: only structural WAV/peak/RMS/clipping in 1A | Fixtures with omissions/repeats/order/silence and human review later |
| Long-form / export package | 3 then 8: 5–10 min early pilot, later 30–60+ min | Actual complete exports, approval protection, interruption recovery |
| Resource / cost / quota history | 1A: RAM-before, child peak RSS, duration/RTF, fee=0 | Manifest; GPU untouched; remote quota unknown, never guessed |
| Economy/Performance/Quality/Batch modes | Future: planned, no silent parameter changes | Explicit policy fixtures and measured comparisons |

Future complete export: `narration.wav`, `narration.mp3`, `subtitles.srt`, `timestamps.json`,
`segments/`, `script.original.txt`, `script.spoken.txt`, `quality_report.json`, `manifest.json`.
1A exports the WAV, two scripts and JSON reports; its timestamps describe the whole request as one segment.
They are not word alignments. Unsupported exports are declared in the manifest.

Storage acceptance: total new resources <=25 GiB and free volume space >=10 GiB after a planned operation.
No multiple heavy models loaded at once. A conservative 64 MiB allowance precedes each short generation;
this is not an unlimited long-form quota system. Bootstrap installation sizes are audited separately.
