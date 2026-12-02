# ADR 0043 — Owner-approved Phase 4 working storage grant

2026-12-02. Owner authorizes an additional 4 GiB for the integration release, retaining at least 10 GiB
free on E. No deletion, default sampling/pause changes, model download or implicit Pilot V2 approval.

## Decision

`resources.preflight` accepts an explicitly activated local `state/phase4-budget.json` schema 1.
The grant binds the exact SHA-256 of both unchanged Phase 2/3 ledgers and their minimum historical ceiling.
Active ceiling = historical minimum ceiling + approved additional allowance (at most 4 GiB). This retains
previous unused headroom rather than resetting history. The configured overall assets cap still applies.

The minimum free-space guard is max(configured reserve, grant reserve), with a 10 GiB grant floor.
Every preflight remeasures logical assets and actual disk free space, subtracting the planned write size.
Malformed/expanded/unknown grants, changed/missing historical ledgers and over-budget writes fail closed.
Without a Phase 4 grant, previous Phase 2/3 guards remain active. Deleting the grant restores older constraints.
No activation, reset, renewal, download, cleanup or budget increase occurs at app startup or through the UI.

One explicit local operator activation, authorized by the Owner's Phase 4 Integration Release request,
backs up the ledger bytes and uses create-exclusive publication under the migration lock. The activation
receipt and grant remain outside Git. The 4 GiB addition is not recreated when app restarts or PR merges.

## Validation and scope

Regression covers the new finite ceiling, absolute cap, dynamic free-space/reservation checks, stricter
configured reserve, 10 GiB minimum despite lower settings, malformed/over-grant/changed history and fallback
to previous constraints. No TTS or new export is required to validate storage. RAM/safe-loader/remote
execution/voice consent policies and original production data remain unchanged.

Historical `.local` research storage consumes disk free space but is outside the assets ledger; it is
not deleted to make room. Logical allocation and disk reserve are separate conditions. Long-form export
and ZIP still run their existing separate preflights. Grant approval does not select a listening candidate.