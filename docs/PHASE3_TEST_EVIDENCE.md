# Phase 3 test evidence

Baseline: 87/87 PASS before deployment. Final: 99 passed, 0 skipped.

- [Baseline gate](evidence/phase3/baseline/quality-gate.json)
- [Final tests/lint/format/dependencies](evidence/phase3/final/quality-gate.json)
- [JUnit](evidence/phase3/final/pytest.xml)
- [Actual Gradio callback workflow](evidence/phase3/ui-callbacks.json)
- [Artifact/model/preview/resource audit](evidence/phase3/final-audit.json)
- [Fresh-vs-cache performance metrics](evidence/phase3/performance-summary.json)

Commands: app Python `-m pytest -q` with AVS_RUN_INTEGRATION=1 and AVS engine/assets variables;
ruff check .; ruff format --check .; uv pip check per locked environment. No regression tests weakened.

Domain tests cover Unicode segmentation, dictionary precedence/no recursion, profile snapshot persistence,
edit/export versioning and timestamps/SRT, cancel/resume, regenerate failure retention/cache bypass across
retry, duplicate OS lease, missing-job crash window/startup reconciliation, schema backup/unknown version,
resource cap, invalid/silent PCM. Real gate retains Nano/Turbo/Piper WAV plus worker/application death cases.

Actual long pilot: 675.646 seconds, 35 segments. Medium target: 155.47 seconds. Incremental: 2 regenerated,
33 unchanged SHA/mtime. Safe-boundary resume keeps first completed job. No automated Owner approval.
Browser E2E BLOCKED by unavailable browser host; API callbacks are explicitly not browser E2E.
All outputs and details: [PHASE3_REPORT](PHASE3_REPORT.md).
