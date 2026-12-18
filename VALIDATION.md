# Validation record

Tested on Windows on 18 December 2026.

## Verified

- Python 3.14; 52 automated tests pass, covering fresh-agent loops, reports, isolation, stopping/restoration, descriptions, local-image requests, schemas, endpoint restrictions, scene forking, and generic geometry operation validation.
- Antigravity CLI 1.6.0 installed and authenticated with Google OAuth.
- Account model list includes `gemini-4-hydrogen-high`; runner explicitly selects it.
- Live Hydrogen image probe correctly identified a blue background and the printed word CHAIR.
- A live critique/editor/reviewer cycle on labeled mock previews completed and exercised rejection/rollback.
- Real chair scenes and two camera renders generated through MCP for Blender 2.6.7, using a separate Blender 5.3 instance on localhost port 9877.
- MCP saved and reloaded `.blend` checkpoints successfully.
- Hydrogen's first real 3D critique selected the short backrest. Its editor changed `back_height` from 0.55 to 0.785 in one operation; the blind reviewer preferred the candidate at confidence 0.92 with no regression, and revision 1 was committed.
- The second real attempt changed `seat_width` from 1.35 to 1.03 and `back_width` from 1.3 to 0.98. The blind reviewer preferred the candidate at confidence 0.95; revision 2 was committed. The run is paused at its two-attempt budget and can be resumed.
- Optional background backend tested with portable Blender 4.5.9: initialization and four refinement attempts with deterministic mock agents. Three candidates accepted and the deliberate fourth regression rolled back to revision 3.
- Twelve-attempt offline mock run: nine accepted revisions and three deliberate regressions rejected.

Automated tests cover invalid edit shapes, extra fields, stale revisions, booleans/nonfinite values, count limits, oversized steps, duplicate/no-op targets, canonical issue targeting, cooldown expiry, exclusive run locks, exact repeated-state rejection, supervisor invocation, stop/resume, and preservation of the committed pointer after a simulated render failure.

## Limits of this evidence

The mock agent uses known target parameters; it is not a visual benchmark. The live test is a small integration experiment, not evidence of reliable reconstruction across arbitrary chair photos. The live reviewer and supervisor are prompted model roles; only the controller's budgets, schema validation, state tracking, and rollback are deterministic.

The live review text also misdescribed some unchanged template geometry. This is direct evidence that bounded edits do not eliminate hallucination; inspect renders and measure task success independently before relying on autonomous quality judgments.

The fixed chair template has overlapping components and visible dark joint artifacts in some renders. It has no UV workflow, joinery, retopology, or rigging. Its mesh validation checks the expected part count. The camera and lighting are fixed. A production asset pipeline would need more complete geometry validation and a richer set of allowed modeling operations.

Hydrogen supervisor decisions have not been quality-benchmarked; supervisor triggering, forced redirection, and cooldowns were verified with scripted agent behavior. Hard power-loss durability and termination during an in-flight GPU render were not tested. Stop is cooperative and model requests have finite timeouts.

## Gada reference extension

The user's Gada_Bheem.png was tested using a new controller-owned 302-part gada template with twelve editable parameters. Both front and oblique renders and real `.blend` checkpoints were produced through Blender MCP. The chair and gada profiles are separated, unknown asset types are rejected, and saved runs reject a different asset type on resume.

The first live gada edit reduced head height from 1.65 to 1.41 and increased radius from 0.94 to 0.96. The reviewer called the changed renders identical and returned a tie, so the controller correctly rejected the candidate. Manual inspection confirms a visible head-shape difference. This is a concrete visual-judge failure despite correct action limits and rollback. No improvement is claimed for that rejected candidate.

The second edit increased rib thickness from 0.032 to 0.0437. It also received a tie and was rolled back. The run finished at its two-attempt budget, with revision 0 retained. This reference has no accepted autonomous improvements in the first test.

The CLI and MCP versions are recorded because both integrations can change. CLI failures, malformed responses, quota exhaustion, and rendering errors pause the run instead of silently changing models or committing an unreviewed scene.

## Shared-description support

Descriptions can be supplied inline, from UTF-8 files, or from config. New runs pin the text in description.txt. An existing run's brief can be updated under the run lock without changing its scene, parameters, revision pointer, or candidate history. Tests verify injection into every role, persistence across config changes, nonempty/size validation, config-relative file resolution, and Windows UTF-8 BOM support. The existing gada received a saved description without resetting its model.

## Local model integration

Qwen3-VL-4B-Instruct (Q4_K_M language weights, Q8_0 projector) ran through llama.cpp b13435 on the RTX 4050 Laptop GPU using Vulkan. The native-image probe passed. One fresh-scrutiny/improver/fresh-scrutiny round applied head_radius 1.11 → 1.05 on a byte-identical fork of the saved gada. Wall time was 37.5 seconds; sampled total GPU-memory peak was 4,068 MiB. Warm decode speed was about 57 tokens/second. Shared descriptions, bounded edits, reports, and original-scene preservation were retained. See LOCAL-MODEL-RESULTS.md for timings, configuration, and the observed limits of the model's visual rationale.

## Separate from-empty-scene test

The local model was then tested with no asset geometry, using a generic primitive renderer and object-operation schema. The saved initial scene validates zero mesh objects. Across construction attempts and retries, one three-object scene was applied; it resembles a crude head/bowl and omits the gada handle. The model repeatedly returned invalid metadata, invalid profiles, unchanged replacements, and claims of ornaments absent from its operations. Revision metadata is now constrained by the protocol schema. A simplified primitive retry did not resolve spatial assembly failures. No manual asset geometry was supplied. See FROM-SCRATCH.md for the exact counts, raw result, and interface limitations.
