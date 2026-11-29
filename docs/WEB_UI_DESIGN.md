# ADR 0020 — Owner-approved web interface

2026-11-29. Owner approved replacing the Gradio presentation layer with a light React/TypeScript editor,
supporting quick creation plus long projects and one voice per project. Python engine/provider/registry,
weights, artifacts and resource guards remain authoritative. No remote compute, paid services or new models.

Vite produces static assets served by the existing local FastAPI/Uvicorn environment, not a production Node
service. The new /api/v1 adapter owns drafts and durable UI tasks in workspace SQLite schema 2. Before v0/v1
migration, SQLite backup API saves a versioned backup; registry schema remains v3. Existing projects/exports
are not rewritten. A single local executor owns background generation and assembly, preserving per-job OS
claims and manual retries (max three attempts). Persist production ID/task identity before generation;
duplicate request keys return the same task. After process death, tasks become interrupted, not auto-retried.

Drafts have optimistic revisions plus browser IndexedDB recovery copies. Conflicting tabs must preserve
local text and choose a new draft rather than silently overwrite. The new browser API requires same-origin
JSON requests with X-Studio-Client; production binds 127.0.0.1 only. Media uses validated IDs and allowlisted
artifact names, never caller-supplied absolute paths. Generated files validate checksums before playback or
download. Progress avoids repeated whole-library QC by caching validated artifacts by size/mtime.

One click creates a project, generates missing segments, assembles WAV and publishes a versioned bundle.
Changed paragraphs invalidate only their affected segments; old audio and export versions remain intact.
Current generation is read-only in the editor; safe stop is acknowledged only after the active segment.
Owner review/rights remain explicit. Profile edits affect new projects only; choosing a new voice for an
existing project explicitly invalidates its current audio, never changes a voice as an error fallback.

Gradio remains mounted at /legacy, with compatibility aliases for /config and /gradio_api. CLI `ui --legacy`
retains the original standalone root API. `ui` / Start-Studio.ps1 defaults to the web UI for new launches.
During rollout, use a separate port and leave the Owner's old unsaved page running. No browser refresh or
server shutdown is performed merely to replace the UI.

Frontend dependencies are exact-pinned with package-lock.json. Runtime needs only the built assets and
existing Python environment. node_modules, browser test tools/cache and generated outputs stay out of Git.
Native WAV, segment-level SRT and ZIP only; no unsupported MP3/emotion/seed controls or invented ratings.
