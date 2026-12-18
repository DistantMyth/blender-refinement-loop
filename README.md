# Blender Refinement Loop

A local Python controller alternates a fresh, memoryless scrutiny agent with an improver. Every agent receives a shared written description alongside the reference image. Scrutiny inspects the current scene without prior iteration context; the improver makes up to three bounded changes and explains each one. Valid rendered changes become new revisions without an AI accept/reject gate. You decide when to stop or restore an earlier revision. Authored chair/gada templates and a separate experimental from-empty primitive builder are available. This is not an unrestricted image-to-mesh system.

![Procedural gada after two improvement rounds](docs/gada-preview.png)

*An authored procedural gada template after agent parameter edits. This is **not** the local model's from-scratch output. See the separate experiment below for that result.*

## Workflow and agent responsibilities

```mermaid
flowchart TD
    D[Reference image + shared description] --> S[Fresh scrutiny session]
    C[Current render + parameters] --> S
    S --> I[Fresh improver session]
    I --> V{Validate 1-3 explained changes}
    V -->|valid| B[Trusted Blender script through MCP]
    V -->|invalid| S
    B --> R[Render + structural checks]
    R --> P[Save revision + exact report]
    P --> C
```

| Agent | Receives | Returns |
| --- | --- | --- |
| Scrutiny | Reference, current front/side renders, shared description, current parameters/bounds | One visible actionable mismatch, evidence, confidence |
| Improver | Image/description context, current scrutiny, revision and edit constraints | 1–3 parameter updates, an exact summary, and a reason/expected effect per update |

Scrutiny receives no previous renders, iteration/revision numbers, past critiques, change reports, or controller history. Each invocation uses a new CLI conversation and temporary image workspace. The shared description is stable project intent, not progress memory. The controller retains history for recovery and cycle detection without passing it to scrutiny.

There is no automatic quality-based acceptance, rejection, or completion decision in the default workflow. Valid edits may worsen the scene; saved revisions let the operator restore a preferred result. See [FRESH-LOOP.md](FRESH-LOOP.md) for the complete loop and restore commands.

## Windows quick start

Requires Windows 10/11, Python 3.11 or newer, and Blender 4.5 LTS (tested version recorded in VALIDATION.md). Hydrogen runs on Google's servers; rendering defaults to CPU, so a 6 GB GPU is not required by this prototype. Image requests consume your Antigravity quota.

Open PowerShell in this folder. If execution policy blocks local scripts, use `powershell -ExecutionPolicy Bypass -File .\setup.ps1` for that invocation.

Clone the repository first:

```powershell
git clone https://github.com/DistantMyth/blender-refinement-loop.git
Set-Location blender-refinement-loop
```

1. Install the official Antigravity CLI using [Google's Windows instructions](https://antigravity.google/docs/getting-started/). The documented installer is:

   ```powershell
   irm https://antigravity.google/cli/install.ps1 | iex
   ```

   Gemini CLI is a different executable. During development, Gemini CLI 0.74.1 did not list Hydrogen; Antigravity CLI 1.6.0 did. This runner uses `agy`, not `gemini`, and pins a model rather than silently falling back.

2. Set up this project:

   ```powershell
   .\setup.ps1
   ```

   This creates `.venv`, installs Python dependencies, and generates `config.json` with local executable paths. It leaves an existing config unchanged. If `agy` isn't on PATH, its usual location is `$env:LOCALAPPDATA\agy\bin\agy.exe`.

3. Authenticate and verify your available model slug:

   ```powershell
   & "$env:LOCALAPPDATA\agy\bin\agy.exe" login
   & "$env:LOCALAPPDATA\agy\bin\agy.exe" models
   ```

   Set `model` in `config.json` to a Hydrogen slug listed for your account; this prototype was configured with `gemini-4-hydrogen-high`. Do not paste account credentials into config files. OAuth credentials remain managed by the CLI.

4. Test image understanding before spending quota on a run:

   ```powershell
   .\.venv\Scripts\python.exe controller.py probe
   ```

   Expected: blue background and the word `CHAIR`. The probe fails if the response does not match. Each role uses a fresh CLI session, temporary image workspace, plan mode, and per-session permissions denying commands, file writes, MCP calls, and web access. Only the controller talks to Blender MCP.

5. Download Blender from [blender.org](https://www.blender.org/download/lts/4-5/). Start a **separate disposable Blender instance** with the bundled upstream MCP add-on:

   ```powershell
   .\start-blender.ps1 -BlenderExe 'C:\Program Files\Blender Foundation\Blender 4.5\blender.exe'
   ```

   This loads the add-on from the pinned Python package without installing it into Blender preferences. It starts Blender with factory startup and an MCP server on localhost port 9877, separate from the upstream default of 9876. The launcher hides the window; use the taskbar to show it if desired. Do not run another MCP server on that port. The controller clears the scene in this instance, so do not use an instance containing unsaved personal work.

   Alternative: install and enable the upstream add-on through Blender's UI, then connect it on a dedicated port and match `blender_port` in config.json. [Upstream setup](https://github.com/ahujasid/mcp-for-blender#installing-the-blender-addon). Do not connect the unrestricted upstream MCP to the Hydrogen role sessions.

6. Initialize a deliberately poor chair and a synthetic reference chair:

   ```powershell
   .\.venv\Scripts\python.exe controller.py init --run runs\chair-01 --description-file descriptions\chair.txt
   ```

   This creates actual `.blend` files plus reference and side renders, then restores the poor chair. It can take a minute. For your own reference instead:

   ```powershell
   .\.venv\Scripts\python.exe controller.py init --run runs\my-chair --reference 'C:\Images\chair.png'
   ```

7. Run a bounded experiment:

   ```powershell
   .\.venv\Scripts\python.exe controller.py run --run runs\chair-01 --iterations 10
   ```

   A finite run makes one fresh scrutiny call before each improvement and one final scrutiny of the resulting scene (normally 2N+1 calls for N improvements). `--iterations` is an operator-selected budget, including invalid proposals and uncertain critiques. Without this flag, or with `--until-stopped`, the loop continues until you stop it. Agents cannot declare the task complete. Technical errors can still pause the run.

8. Inspect or stop from another terminal:

   ```powershell
   .\.venv\Scripts\python.exe controller.py status --run runs\chair-01
   .\.venv\Scripts\python.exe controller.py stop --run runs\chair-01
   ```

   Stop is cooperative: an in-flight CLI request/render may finish before the controller checks the flag. It never commits a candidate after detecting STOP. Ctrl+C also attempts to restore the committed scene. To resume after a stop:

   ```powershell
   .\.venv\Scripts\python.exe controller.py clear-stop --run runs\chair-01
   .\.venv\Scripts\python.exe controller.py run --run runs\chair-01 --iterations 10
   ```

## Results and recovery

- `state.json`: authoritative current revision and checkpoint path.
- `revisions/000000`: initial scene; later numbered folders are applied, validated revisions, not claims of quality improvement.
- `candidates/<attempt>`: improver responses, scenes, renders, and exact change reports.
- `latest-changes.md` / `.json`: the last applied edits, with controller-verified before/after values, reasons, and expected visible effects.
- `latest-scrutiny.json`: independent scrutiny of the current scene, with no previous iteration context supplied to that agent.
- `history.jsonl`: changes, independent scrutiny, validation blocks, invocation/session identifiers, and errors.
- `reference/`: synthetic reference scene or normalized user image.
- `description.txt`: persistent shared intent, supplied to every agent independently of iteration history.

Open the `.blend` named by `state.json` in Blender. Do not guess the highest numbered revision: interrupted copies may leave orphan folders. The controller writes all candidate artifacts before atomically replacing the committed pointer, and reloads that pointer on every resume. It uses an OS file lock to prevent two controllers owning the same run.

On quota/authentication/CLI/render errors, the controller pauses, preserves the committed revision, and attempts to restore the live scene. Fix the problem and rerun `run`. Failed restoration is recorded in history; restart the disposable Blender instance if necessary. Attempts consumed before a crash retain their IDs.

## Add the shared description

Describe what the object should be: its intended use, silhouette, materials, style, and constraints. The description accompanies the image for every role. It can clarify unseen design intent, but it does not expand the selected template's supported editing operations.

During initialization, use either inline text or a UTF-8 file:

```powershell
.\.venv\Scripts\python.exe controller.py init --run runs\oak-chair --reference 'C:\Images\chair.png' --description 'A sturdy weathered oak chair with four legs and an upright slatted back. Match the reference proportions and keep the construction coherent from other views.'
```

```powershell
.\.venv\Scripts\python.exe controller.py init --run runs\oak-chair --reference 'C:\Images\chair.png' --description-file descriptions\chair.txt
```

Config also supports `description` and `description_file`. Relative file paths resolve against the config directory, not the terminal's current directory. CLI initialization text overrides config; template defaults apply when no description is supplied. Text must be nonempty and at most 20,000 characters. Windows UTF-8 BOMs are supported.

New runs save the chosen description in `runs/<name>/description.txt`. The saved brief takes precedence over later config edits, keeping the goal stable when resuming.

To update an existing run, stop its active controller and use:

```powershell
.\.venv\Scripts\python.exe controller.py set-description --run runs\gada-bheem --description-file descriptions\gada.txt
```

This changes the shared brief and records a description event. It does **not** change the scene, parameter values, revision pointer, or old candidates. Resume the same run afterward. Older runs without a saved brief fall back to config/template text; `set-description` pins one explicitly.

## Gada / ceremonial mace example

Copy the working config so executable paths remain correct:

```powershell
$cfg = Get-Content config.json -Raw | ConvertFrom-Json
$cfg | Add-Member asset 'gada' -Force
$cfg | Add-Member description_file 'descriptions/gada.txt' -Force
$cfg | ConvertTo-Json -Depth 8 | Set-Content -Encoding utf8 config.gada.json

.\.venv\Scripts\python.exe controller.py --config config.gada.json init --run runs\gada-bheem --reference 'C:\Images\gada.png'
.\.venv\Scripts\python.exe controller.py --config config.gada.json run --run runs\gada-bheem --iterations 2
```

The gada includes a hammered iron head, gold ribs/bands, floral wire relief, gemstones, a finial, lotus-inspired collars/pommel, ringed grip, and wrist loop. Twelve parameters control proportions and materials. Fine engravings, filled lotus petals, arbitrary new mesh parts, and exact jewel cuts are not supported by its current edit vocabulary.

Alternatively, copy `config.gada.example.json` and replace its placeholder executable paths. For continued operation, use `--until-stopped`; from another terminal use `controller.py stop --run runs\gada-bheem`. Stop is cooperative and checked between requests and before commits.

## Use a local vision model

The `local` provider supports a loopback OpenAI-compatible vision server such as llama.cpp. Images are attached directly; no CLI file tools or cloud inference are involved. See [LOCAL-MODEL.md](LOCAL-MODEL.md) for Windows runtime/model setup, GPU selection, configuration, and performance limits.

A real RTX 4050 6 GB test completed a gada refinement round in 37.5 seconds with a sampled peak of 4,068 MiB GPU usage. The model passed its vision probe and produced a valid bounded edit. See [the measured results and quality caveats](LOCAL-MODEL-RESULTS.md); this is a small integration test, not a reconstruction-quality benchmark.

Use `fork` to test another provider on an existing scene without rebuilding it or changing the original run:

```powershell
.\.venv\Scripts\python.exe controller.py --config config.local.json fork --source-run runs\gada-bheem --run runs\gada-local-qwen4b
.\.venv\Scripts\python.exe controller.py --config config.local.json run --run runs\gada-local-qwen4b --iterations 1
```

The model, reference, parameters, and shared description are copied from the source checkpoint. The first local revision is a provenance-marked copy, not a fresh blockout.

## Test creation from an empty scene

The template/fork examples test editing existing geometry. To have the model choose the geometry itself, use `freeform_controller.py`, which starts with zero asset objects and executes only generic primitive operations. No chair/gada asset script is called. See [FROM-SCRATCH.md](FROM-SCRATCH.md) for the raw result and protocol/tool limitations.

**Observed result:** Qwen3-VL-4B produced only three overlapping head components, failed to build the handle, and repeatedly proposed invalid or no-op changes. The earlier polished preview should not be interpreted as evidence of autonomous creation from scratch.

The host provides camera/lights, generic materials, and primitive implementations. The model chooses all asset objects, dimensions, placements, and materials. Operations remain limited to three per round, with saved reports and checkpoints.

## Read the exact change reports

The improver supplies one reason and predicted visible effect per operation. After trusted code applies and renders the edits, the controller records actual before/after values from its own state:

| Parameter | Before | After | Reason | Expected effect |
| --- | ---: | ---: | --- | --- |
| `rib_thickness` | 0.032 | 0.0435 | Gold ribs appear too thin | Broader head bands |
| `head_radius` | 0.94 | 1.11 | Head silhouette appears too narrow | Wider, squatter head |

These values come from a live integration experiment. Successful application/rendering is verified; visual improvement is for the operator to assess. Each revision saves its own `changes.md` and `changes.json`; `latest-changes.*` provide a convenient current report. Reports are not supplied to the next scrutiny agent.

```text
runs/my-run/
  description.txt
  state.json
  history.jsonl
  latest-changes.md
  latest-changes.json
  latest-scrutiny.json
  reference/reference_view.png
  revisions/000001/
    scene.blend
    parameters.json
    reference_view.png
    side_view.png
    changes.md
    changes.json
  candidates/000001/
```

To restore a revision yourself, stop the active controller first:

```powershell
.\.venv\Scripts\python.exe controller.py --config config.gada.json restore --run runs\gada-bheem --revision 0
```

Later revisions remain on disk. Continuing creates a new revision number instead of overwriting that branch.

## What is enforced

- One proposal per attempt, with **one to three distinct parameter updates** across that entire proposal.
- Eight chair or twelve gada parameters, finite numeric values, explicit ranges, and a maximum step of 25% of each parameter's range.
- Exact JSON proposal keys; no Python snippets, arbitrary paths, unknown parameters, repeated targets, or no-op edits.
- A proposal must address its selected canonical issue and name the current revision.
- Repeated parameter states are blocked to limit exact cycles. On migration, old candidates rejected only by the visual judge can be retried; existing scene revisions stay preserved.
- Three technically blocked edits on an issue trigger a five-attempt cooldown. This bookkeeping stays outside scrutiny context.
- Every candidate uses the trusted Blender template and passes its structural checks before committing.
- Every operation needs an improver explanation. The controller writes actual before/after values after rendering, separately from the model's predicted benefit.
- Stop flags, model timeouts, and saved revisions remain available. The default fresh loop has no quality-based stopping condition or default iteration cap.

These controls bound actions. They do not guarantee accurate criticism or visual improvement. A technically valid change may worsen the scene; use `restore` to choose a previous checkpoint. Mesh validation does not establish production suitability. Approximate cycles with slightly different values can still occur. The original A/B workflow remains available only with `"loop_mode": "compare"` and an explicit iteration budget, for reproducing historical experiments.

## Offline tests and mock demo

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe controller.py --config config.mock.json init --run runs\offline-01
.\.venv\Scripts\python.exe controller.py --config config.mock.json run --run runs\offline-01 --iterations 12
```

Mock mode uses a deterministic parameter oracle, draws labeled 2D previews, and deliberately makes every fourth edit worse. Fresh mode keeps that technically valid change so the operator can inspect and restore it; legacy comparison mode rejects it. **Mock `scene.blend` files are text placeholders, not Blender assets.** Do not switch a mock run to live mode; initialize a new run.

For real Blender rendering with mock agents, use `provider: "mock"` and `renderer: "mcp"` in a separate config. This exercises the real Blender transport and rollback without cloud quota; it does not evaluate vision.

## Optional background Blender backend

To render in isolated Blender processes without a running MCP instance, set:

```json
{
  "renderer": "blender",
  "blender_exe": "C:/Program Files/Blender Foundation/Blender 4.5/blender.exe"
}
```

Retain the provider/CLI/model settings from your existing config. Each candidate starts a new background process, and errors discard that candidate without modifying the committed checkpoint. MCP mode is useful for watching the scene and is the default.

## Configuration reference

| Field | Purpose |
| --- | --- |
| `provider` | `hydrogen` for hosted CLI, `local` for a loopback vision server, `mock` for tests |
| `loop_mode` | `fresh` by default, optional historical `compare` mode |
| `asset` | `chair` by default, or `gada` |
| `description` / `description_file` | Shared goal when initializing a run |
| `cli_exe` | Absolute path to `agy.exe` |
| `model` | Exact account-supported model slug |
| `renderer` | `mcp`, `blender`, or chair-only `mock` |
| `mcp_command` | Executable/argument array for the upstream server |
| `blender_port` | Disposable instance port; default 9877 |
| `blender_exe` | Blender executable for background rendering |
| `render_timeout` | Controller-side rendering timeout, seconds |
| `api_base` | Local provider endpoint, e.g. `http://127.0.0.1:8080/v1` |
| `image_max_edge` | Local native-image resizing limit, default 512 |
| `model_timeout` | Local model request timeout, default 300 seconds |

Local configs, environment files, run histories, and machine-specific guides are excluded from version control. OAuth credentials remain managed by the CLI, not this repository.

## Source layout and tests

| File | Responsibility |
| --- | --- |
| `controller.py` | CLI, initialization, dispatch, legacy comparison loop |
| `fresh_loop.py` | Fresh-agent loop, reports, operator restoration |
| `brief.py` | Shared-description persistence, validation, updates |
| `model.py` | Fresh CLI sessions, prompts, shared description injection |
| `local_model.py` | Stateless loopback vision requests and role-specific response schemas |
| `fork_run.py` | Copy a committed scene/brief to a new model experiment |
| `freeform_controller.py` | Experimental empty-scene construction loop |
| `scene_ops.py`, `freeform_scene.py` | Counted generic geometry operations and trusted execution |
| `core.py` | Edit validation, state storage, checksums, locks |
| `rendering.py` | MCP, background Blender, mock renderer |
| `asset_profiles.py` | Allowlisted assets, defaults, bounds |
| `chair_scene.py`, `gada_scene.py` | Trusted procedural geometry/material builders |
| `descriptions/` | Editable example briefs |
| `setup.ps1`, `start-blender.ps1` | Windows setup and disposable instance launch |
| `start-local-model.ps1`, `stop-local-model.ps1` | Local vision server launch and checked shutdown |

The unit tests require neither Blender nor model authentication. Install dependencies in a virtual environment with `python -m pip install -r requirements.txt`, then run `python -m pytest -q`. Tests cover limits, stale revisions, exact reports, fresh context isolation, stopping, restoration, scene preservation, locks, repeated states, and description injection/persistence. GitHub Actions is configured for Windows/Linux with Python 3.11/3.14. [VALIDATION.md](VALIDATION.md) records local integration results and limitations.

To add an asset, implement a trusted template, explicitly register its script, define bounded parameters, supply a description, and test its structural checks. Allowing arbitrary agent-authored Python would remove the current enforcement boundary.

## Troubleshooting

- **Login or unknown model:** run `agy login` and `agy models`, then use the exact supported model slug. Quotas and availability depend on the account.
- **Connection refused:** start disposable Blender and match its port. The direct-loaded add-on may produce an upstream warning about not being installed in preferences; that alone is not a connection failure.
- **Repeated critique:** fresh agents can share blind spots and repeatedly choose the same issue. Cycle guards/cooldowns do not guarantee progress.
- **Missing detail:** the description does not expand the template vocabulary. Scaling wire ornaments cannot reproduce all engraved surfaces.
- **Worse revision:** fresh mode intentionally has no AI quality gate. Inspect reports/renders and restore a preferred revision yourself.
- **Slow stopping:** a request or render may finish before the stop flag is checked; it does not forcibly kill Blender during a write.

## Scope and next extensions

The camera, light, wood color, and chair construction are fixed. The synthetic example uses the same template and camera for an achievable first experiment. Arbitrary photos may need camera alignment or a different chair template; forcing more iterations will not solve missing degrees of freedom. Unseen geometry is judged for plausibility, not reference accuracy.

This is a controller project, not an installed Antigravity plugin. You can package its startup instructions, controller launcher, and optional UI into a plugin after the experiment is useful. A skill alone cannot enforce the budgets. Keep unrestricted scene execution behind the controller even if you later package it.

Primary references: [Antigravity headless CLI](https://antigravity.google/docs/cli/headless/), [permissions](https://antigravity.google/docs/permissions/), [Blender MCP](https://github.com/ahujasid/mcp-for-blender).

The repository contains source, tests, example configs/descriptions, and a generated preview. Credentials, original reference images, local run histories, and machine-specific configs are not included. No project license has been selected yet.
