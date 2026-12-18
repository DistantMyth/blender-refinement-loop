# Local model from an empty Blender scene

**Result: poor reconstruction.** Qwen3-VL-4B-Instruct produced a rough head/bowl-like form and did not assemble a coherent gada. This is the raw model-authored result, not the previously authored gada template.

![Raw from-scratch result](docs/from-scratch-preview.png)

## What the model actually received

- The original reference image and shared text description.
- Fresh current front/side renders and the current object list.
- A generic primitive/material vocabulary and a maximum of three object operations per round.
- No existing gada geometry, prebuilt part models, preset dimensions, placement, or authored asset script. The written brief names semantic features but supplies no numerical geometry.

The initial .blend had **zero asset objects**, confirmed by its structural validation. The host supplied only a camera/light rig, generic material presets, and implementations of basic geometry tools. Every asset part and its dimensions/position were chosen by the local model.

## Model and limits

Qwen3-VL-4B-Instruct Q4_K_M with a Q8_0 vision projector, llama.cpp b13435 Vulkan, RTX 4050 Laptop GPU (6 GB), one 6,144-token slot, up to 2,048 generated tokens, and images resized to a 512-pixel long edge. GPU memory observed near the end was 4,352 MiB. This experiment used the same conservative image-token budget as the earlier local editing test.

Each operation adds, replaces, or removes one object. Available tools were spheres, cylinders, cones, cubes, tori, and initially a bounded lathe profile. No arbitrary model-generated Python was executed. Render/validation code was generic; neither chair_scene.py nor gada_scene.py was called.

## Observed outcome

- 16 attempted construction rounds were recorded across the test and retries.
- 1 scene revision was applied, containing 3 asset objects.
- The model placed its head base, decorative surface, and finial at the same center. The finial is effectively buried inside the larger objects.
- It did not construct the shaft, grip, or pommel in the saved result.
- It repeatedly claimed that simple primitives would create ribs, floral relief, and ornate multi-material details that those operations do not create.
- Fresh scrutiny stayed focused on head decoration rather than identifying and building the missing overall structure.

Blocked responses were preserved; invalid or unchanged objects were not silently substituted with hand-authored geometry. One in-flight response was stopped by the operator before applying.

| Validation block | Count |
| --- | ---: |
| Stale scene revision | 6 |
| Lathe heights must increase in 0..1; radii are 0..1 | 1 |
| Replacement must change an existing object | 5 |
| Only lathe objects may have a profile | 1 |
| Object ID already exists | 1 |

Initial responses used the wrong base revision. The harness was corrected to constrain that protocol field to the actual current revision. The model then produced zero-filled lathe profiles; after retaining a valid model-authored scene, the final six-round retry offered simpler primitive tools. No manual geometry corrections were made.

## What this establishes

The earlier attractive gada came primarily from an authored procedural template, with the model adjusting parameters. That editing test did not demonstrate creation from scratch. In this separate empty-scene test, this small local model struggled with spatial assembly, valid geometry specifications, and truthful change descriptions. The primitive-tool interface and small image budget are part of this result; this is not a benchmark of every possible local-model workflow.

## Reproduce

Start the local model server with a 6,144-token context; copy a local config and set max_tokens to 2048. Then use:

```powershell
.\.venv\Scripts\python.exe freeform_controller.py --config config.scratch.json init --run runs\scratch-demo --reference C:\Images\gada.png --description-file descriptions\gada.txt
.\.venv\Scripts\python.exe freeform_controller.py --config config.scratch.json run --run runs\scratch-demo --iterations 6
```

Lathe creation is disabled by default in the simplified tool vocabulary; set allow_lathe to true to expose the advanced profile tool. The exact test history included the initial lathe-enabled failures described above. Every accepted scene and raw response is kept in its run directory.

The pre-existing authored-template gada, its Hydrogen edits, and the earlier local parameter-editing fork remain preserved in separate runs.
