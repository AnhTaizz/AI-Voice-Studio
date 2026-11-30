# ADR 0022 — Voice quality experiments, 2026-11-29

Owner-authorized Sprint 01 starts from 7c5af173 on a separate worktree/branch. React/FastAPI,
SQLite workspace v2, registry v3, isolated workers, OS claims and resource/retry guards remain.
No model downloads, remote jobs, external-script disclosure, paid fallback, training or automatic push/merge.

- Existing TTS defaults/cache identities remain identical. Turbo accepts an explicitly opt-in, versioned
  `parameters.experiment` profile only. Expand all supported settings before fingerprinting; validate in
  both application and standalone worker. No seed/speed/emotion support is inferred. Experimental max_chars
  never exceeds reviewed 140; frame limit never exceeds reviewed 300. Verify prompt+generation against
  the pinned model's max_position_embeddings. Trace actual chunks, gaps, phonemes, caps and applied settings.
- Export gets versioned legacy-fixed-v1/adaptive-silence-v1 policies; legacy remains the default. Adaptive
  adds only missing silence, never trims/fades segments. Keep raw PCM and old exports; compute timestamps
  from actual frames. New SRT defaults to current edited original text; spoken SRT is an explicit option.
- Optional sentence-aware segmentation is experimental and preserves every source character, protects
  known/multiword names and stays within the existing model character limit. No production resegmentation.
- Add a versioned `studio_quality_state` extension table with a pre-extension SQLite backup. Do not bump
  the existing PRAGMA schema or rewrite old records. Namespaced JSON stores pronunciation metadata,
  intelligence cache and quality runs. Legacy dictionary rows remain intact. The current reader merges
  eligible, explicitly approved extended rules into the existing one-pass/scope-aware dictionary.
  Legacy app readers ignore extension records safely. Reapply requires a preview token and affects only
  changed spoken segments, preserving versions, original import and unaffected audio.
- Text intelligence is separate from TTS/compute. Local/manual JSON modes only are active. Gemini/CLI
  stay unavailable pending actual configuration/authorization/terms. Strict structured schema, bounded
  batches, deduplication and cache; punctuation/boundary changes preserve letters/numbers and require
  approval. No LLM-generated command execution or automatic story rewriting.
- Baseline artifacts and controlled A–E experiment runs are external immutable/versioned artifacts with
  explicit cache/reuse provenance. A/B UI may shuffle and hide configuration labels. Diagnostics never
  assign listening scores. C/E pronunciation candidates are unverified experiments, not approved readings.
- Persistent/batch production workers are a proposal only unless independent recovery/cancel/resource
  evidence justifies changing the worker lifecycle. Keep the existing subprocess boundary for this sprint.
