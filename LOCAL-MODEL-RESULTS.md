# Local model test — Qwen3-VL-4B-Instruct

**This experiment tests editing an existing authored asset, not generation from an empty scene.** The separate [from-scratch experiment](FROM-SCRATCH.md) performed poorly and is documented independently.

Tested on an NVIDIA RTX 4050 Laptop GPU (6,141 MiB VRAM) and a machine with 16 GB RAM. The llama.cpp b13435 Vulkan backend selected the NVIDIA device explicitly. Language weights used Q4_K_M quantization and the vision projector used Q8_0. Both downloads passed their publisher-LFS SHA-256 checks.

The local run was forked from saved gada revision 2 without rebuilding. Its baseline .blend is byte-for-byte identical to that checkpoint. The original Hydrogen run remains at revision 2; local edits are saved separately. The image and shared project description were carried over.

| Check | Measured result |
| --- | --- |
| Vision probe | Passed: blue background and CHAIR read correctly; 43.0 s |
| One improvement round + final fresh scrutiny | 37.5 s, including CPU Blender rendering and MCP overhead |
| Sampled GPU memory peak during the round | 4,068 MiB (3.97 GiB), total GPU usage |
| Context / inputs | One 4,096-token slot; image long edges limited to 512 pixels; server image-token cap 512 |
| Inference endpoint | Loopback only; no cloud fallback or model tools |

| Agent | Request time | Generated tokens | Decode tokens/s |
| --- | ---: | ---: | ---: |
| scrutiny | 13.22 s | 42 | 58.12 |
| improver | 4.09 s | 170 | 57.32 |
| scrutiny | 1.81 s | 46 | 57.15 |

## Actual edit

`head_radius`: **1.11 → 1.05**, one allowed operation. It passed the same schema, count, step-size, revision, and render checks as hosted-model edits. The local improver described the original head as too bulky relative to the shaft.

The next scrutiny was a new stateless request. It selected head radius again with confidence 0.95. Its explanation linked a larger radius to a more spherical, less squat shape, which is a questionable causal claim. The edit is technically valid; this small test does not prove improved reference fidelity or dependable visual reasoning.

The probe was the first inference and included cold-path overhead. The approximately 57 tokens/s values are warm decode speeds, not end-to-end request speeds. Download time and server loading are excluded from the refinement-round figure. GPU memory was sampled about once per second and includes display/Blender use; this is not a guaranteed worst-case bound.

The runtime warned that Qwen-VL grounding tasks may need at least 1,024 image tokens. This conservative 512-token/image test verifies basic vision and a bounded edit, not high-resolution grounding or detailed engraving quality. Higher image budgets would need another memory/context test.

## Files and continuation

The resulting scene remains in the local run folder; private run data and the original reference image are not uploaded.

[Local setup guide](LOCAL-MODEL.md)

The original gada outputs are preserved. The local test is paused at its one-round operator budget. Model files remain downloaded for reuse. The model server was stopped after testing to release GPU memory; restart the helper before continuing.
