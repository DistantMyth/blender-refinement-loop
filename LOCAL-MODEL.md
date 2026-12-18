# Local vision models with llama.cpp

The `local` provider sends native image attachments and a shared description to an OpenAI-compatible **loopback** server. Each request contains one current user message, no prior assistant history, and no tools. There is no cloud fallback. The same edit limits, reports, stop controls, and saved revisions apply.

## Model and runtime

A conservative starting point for a 6 GB NVIDIA GPU is [Qwen3-VL-4B-Instruct GGUF](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct-GGUF):

- `Qwen3VL-4B-Instruct-Q4_K_M.gguf`: about 2.5 GB of language-model weights.
- `mmproj-Qwen3VL-4B-Instruct-Q8_0.gguf`: about 454 MB for the vision component.

Download both. File sizes are not total VRAM consumption; context, image encoding, and runtime buffers also need memory.

Use the matching Windows x64 package from the [official llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases). Vulkan builds can use an NVIDIA GPU without separate CUDA runtime DLL bundles. CUDA builds are also possible, with their matching dependencies. Do not commit model weights to the repository.

## Start the server on Windows

Inspect available devices first:

```powershell
& 'C:\Tools\llama\llama-server.exe' --list-devices
```

Select the device that actually identifies your discrete GPU. On a laptop, `Vulkan0` may be Intel integrated graphics. The test machine's RTX 4050 was `Vulkan1`.

```powershell
.\start-local-model.ps1 `
  -ServerExe 'C:\Tools\llama\llama-server.exe' `
  -ModelPath 'C:\Models\Qwen3VL-4B-Instruct-Q4_K_M.gguf' `
  -ProjectorPath 'C:\Models\mmproj-Qwen3VL-4B-Instruct-Q8_0.gguf' `
  -Device Vulkan1
```

The helper binds to `127.0.0.1:8080`, selects the same GPU for the language model and projector, requests full layer offload, uses one slot and a 4096-token context, and limits image-token budgets. Logs and the launch record are under `.local-server/`, which is gitignored. Wait for `http://127.0.0.1:8080/health` to report ready. Check stderr logs for actual offload and allocations; do not infer GPU use merely from having a GPU installed.

If a backend cannot run the projector on the selected device, inspect the server's supported flags and use CPU projector offload as an explicit fallback. Record that difference when measuring performance.

## Configure this project

Copy `config.local.example.json` to `config.local.json` and replace `mcp_command` with your existing executable path. No Antigravity authentication or CLI is needed by the local provider itself; Python dependencies, the local server, and Blender MCP are sufficient.

Important fields:

| Field | Meaning |
| --- | --- |
| `provider` | `local` |
| `model` | Server alias, default helper alias `qwen3-vl-4b-local` |
| `api_base` | `http://127.0.0.1:8080/v1` |
| `image_max_edge` | Image preprocessing limit; 512 is a small-VRAM starting point |
| `max_tokens` | Maximum generated response tokens; 1024–1536 is usually sufficient |
| `model_timeout` | HTTP request timeout in seconds |
| `temperature` | Default 0.1 for structured proposals |

The provider validates loopback addresses and bypasses HTTP proxies. It sends PNG images as base64 data URLs, labels each image, and requests role-specific JSON-schema output. Structural schemas constrain response shape; the controller still validates parameter bounds, revision numbers, no-ops, and change counts.

Test vision before attempting edits:

```powershell
.\.venv\Scripts\python.exe controller.py --config config.local.json probe
```

## Continue from an existing model without altering its original run

Fork the committed scene and description into a new run:

```powershell
.\.venv\Scripts\python.exe controller.py --config config.local.json fork --source-run runs\gada-bheem --run runs\gada-local-qwen4b
.\.venv\Scripts\python.exe controller.py --config config.local.json run --run runs\gada-local-qwen4b --iterations 1
```

Forking copies the current `.blend`, parameters, renders, reference, and shared description. It does not rebuild the asset. The copied scene becomes revision 0 of the local experiment, with source revision provenance in state/history. The original run remains unchanged, making comparisons easier. Do not switch the provider field directly in an existing run's state file.

To initialize a new local-model run, use the usual `init --reference ... --description-file ...` command instead. The selected asset must match its template.

## Inspect and stop

Reports have the same paths as Hydrogen runs. Local `model_response` events additionally include elapsed request time, token usage, server timing data, and actual image dimensions. First-request loading/compilation can make timings slower than later calls. A correct JSON response does not establish correct visual reasoning; inspect evidence, proposed edits, and the rendered scene.

Stop the refinement controller using its stop flag. To release the model server's GPU memory afterward:

```powershell
.\stop-local-model.ps1
```

The helper checks the saved executable and process start time before stopping the recorded PID. This stops only the model server, not Blender. Restart the server helper before continuing local inference.

## Troubleshooting

- **Out of memory:** use a smaller image budget/context, unload other GPU models, or use a smaller vision model. Keep sufficient context for the prompt and output; blindly shrinking it can truncate requests.
- **Server rejects a schema:** verify the runtime supports OpenAI-compatible JSON-schema responses, and inspect its logs. No cloud fallback is attempted.
- **Response hits `max_tokens`:** the response is rejected before applying an edit. Increase the response budget within available context.
- **Low-quality edits:** small vision models may confuse proportions, ornaments, or materials. Parameter validation limits effects but cannot make the criticism true.
- **No GPU offload:** check `--list-devices` and the explicit device selection, especially on Intel/NVIDIA laptops.
