# Remote execution design — not implemented

Kaggle, Colab and Modal are future ComputeProvider adapters. No account, token, notebook, job, GPU instance,
paid endpoint or quota workaround has been used in 1A. Local CPU is the only selectable provider.

A remote request envelope must carry schema/job/segment IDs, original/spoken hashes, engine/runtime/base
model revision, model files and reference fingerprints, parameters, output requirements and resource/cost
policy. Transports upload only required artifacts with an explicit retention/privacy policy. The remote
runtime verifies hashes and supported capabilities before work; it cannot substitute another voice/model.

Return status, artifacts with checksums, load/inference/transfer times, device and resource metrics,
quota provenance, estimated/actual costs and errors. Unknown quotas must be marked unknown or user-supplied,
not inferred from unofficial assumptions. Exhausted quota pauses work for an explicit decision; it never
enables a paid provider or bypasses provider limits.

Interrupted inference can resume only at validated segment boundaries with a compatible request hash.
Full training-state resume additionally requires optimizer, scheduler, RNG and data-cursor state plus
compatible engine/base/tokenizer/dataset/preprocessing versions. Adapter-only weights may initialize an
adapter but are not a full checkpoint. Transfer across providers is conditional on this compatibility.

Phase 3B tests: identical identities across local/remote, corrupted upload rejection, disconnect/restart,
quota exhaustion, cost ceiling rejection, duplicate completion idempotency and immutable approved segments.
Before remote implementation, the owner chooses provider, allowed data transfer, free quota evidence and
any spending ceiling. Current code deliberately fails unsupported provider requests before creating jobs.
