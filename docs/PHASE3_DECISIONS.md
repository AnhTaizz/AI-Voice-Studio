# Phase 3 decisions

## ADR 0018 — Durable production workspace

Owner explicitly authorizes segment production in Phase 3. Preserve the modular monolith, engine/provider
protocols and existing registry v3. A separate SQLite `state/production.sqlite3` (schema 1) owns projects,
dictionary and profiles; no migration of generation records is required. Unknown schemas fail. Before a
future workspace schema migration, SQLite backup API copies the prior database. The live registry v3 is
backed up before deployment. This isolates the new domain without replacing the existing registry contract.

Stable production/segment IDs, immutable original import and configuration snapshots, serialized state,
production OS leases and the existing per-job claims prevent duplicate generation. Persist job ID before
dispatch. A failed explicit regeneration keeps old version artifacts, remembers cache bypass across retry,
and never exports stale audio for edited text. Resume is an explicit user action and skips valid current
segments. At restart reconcile a stale running production against existing job receipts. No automatic retry.
Manual job retries retain max three attempts. Existing audio and previous export directories remain intact.

Cancellation requests are durable flags, checked between segments. UI says STOP_REQUESTED until a safe
boundary is reached. Current sampling completes; no false mid-request cancellation guarantee. Browser
closure does not own worker lifetime; the application owns generation. Export requires all current segments
valid, writes into a `.part` directory then renames, uses actual PCM frames plus explicit pauses for segment
timestamps/SRT; no word alignment. Native PCM16 mono only in this milestone, no implicit resampling or
loudness processing. MP3 remains optional without a configured encoder.

## ADR 0019 — Scoped pronunciation and profile snapshots

Global < channel < project, NFC normalization and one regex pass with Unicode word boundaries; replacements
do not recurse. Keep exact imported text; spoken transformations and dictionary fingerprint are stored per
segment. Dictionary changes do not silently mutate existing projects: Owner reapplies via segment edit.
Profile edits affect new productions only. No sample profile assigns a voice as Owner-approved.
Effective spoken text drives existing synthesis cache; dictionary fingerprint is additional segment lineage.
No output change means no needless core cache invalidation. Processing version is stored; native-only
assembly preserves raw segments. Commercial clearance and listening approvals remain explicit, separate.

Resource ledger adds <=3 GiB growth to existing 25 GiB total / 10 GiB free guards. Automatic benchmark
runner reads a persisted six-hour deadline and checks time at segment boundaries; each engine request
keeps the existing 180-second timeout. No weights, ASR, dependencies or remote providers are installed.
