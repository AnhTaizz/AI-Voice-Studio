# AI Voice Studio working agreement

This independent repository implements the owner's 2026-11-28 bootstrap brief.
Canonical deployment: `E:\AI-Content-Studio\AI-Voice-Studio`.
Development workspace entry: `E:\Projects\AI\AI-Content-Studio\AI-Voice-Studio`.
That entry is a junction to this sole physical repository, not another source copy.
The parent workspace hosts independent child projects; current scope is Voice Studio only.
Archived `.phase*`/`.webui` staging is not the active source. See docs/REPOSITORY_LAYOUT.md.
Shared assets: configure `AVS_ASSETS_DIR`; the owner's initial location is
`E:\AI-Content-Studio\AI-Assets\voice-studio`.

- Read `docs/PROJECT_STATE.md`, `docs/DECISIONS.md` and `docs/CONTRACTS.md` before changes.
- Preserve existing files and approved contracts. Record material changes in an ADR.
- Do not access, move or modify `E:\ProjectDE\AI-storytelling` as part of this project.
- Personal voice production is the priority. SaaS, payments and multi-tenancy are out of scope.
- Keep weights, cache, environments, datasets, checkpoints and output outside Git, on E where possible.
- Local/free first. Never dispatch remote compute, spend money, upgrade accounts or bypass quotas implicitly.
- Check total new resource storage (25 GiB cap) and keep 10 GiB disk free before downloads.
- Install only an explicitly reviewed, pinned allowlist. Verify sizes and SHA-256. Do not run pickle checkpoints
  or `trust_remote_code`. Avoid simultaneous heavy model residency; local provider has an OS lock.
- A voice identity, style, reference asset, engine and model revision are distinct fields.
- Changing provider must preserve engine/model/voice identity; unsupported capabilities must fail clearly.
- Preserve original script separately from spoken text. ASR is a signal, never absolute truth.
- Never label weights-only artifacts as a full-state training checkpoint.
- Default tests must run without model downloads or remote services. Run the opt-in real-engine test for
  engine/runtime changes. Record commands, outputs and limitations before claiming PASS.
- Do not push, merge, publish, train models or start paid compute as part of this bootstrap.

Run commands using `scripts/Invoke-Studio.ps1`, or set the environment explicitly and use the app Python.
Backend startup loads `.env` with OS precedence (ADR 0023). `.env.example` is documentation only.
