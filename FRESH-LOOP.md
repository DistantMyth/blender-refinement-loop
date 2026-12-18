# Fresh scrutiny and explicit change reports

The default workflow is now:

```text
shared description + original reference + current scene
              ↓
new scrutiny agent (empty conversation)
              ↓
improver → 1–3 explained parameter changes
              ↓
validate → render → save a new revision
              ↓
new scrutiny agent (empty conversation)
              ↓
repeat until the operator stops
```

There is no visual A/B acceptance agent, no quality-based automatic rollback, and no agent decision that the asset is finished. Each scrutiny invocation is a new CLI process/session and a fresh temporary workspace containing only reference/current images. It receives the shared project description, current parameters, and the schema, but no iteration number, revision number, earlier renders, previous critiques, change reports, or controller history. The description is fixed intent, not progress memory. Reports are for the operator and do not bias the next scrutiny agent.

The improver receives only the current scene, current scrutiny, and edit constraints. It must state exactly which parameters it proposes to change, why, and what visible effect to inspect. Once trusted code applies and renders those edits, the controller writes:

- `latest-changes.md`: readable table of exact before/after values, the improver's reasons, and predicted visible effects.
- `latest-changes.json`: the same data in structured form.
- `revisions/<revision>/changes.md` and `.json`: permanent per-revision reports.
- `latest-scrutiny.json`: fresh independent scrutiny, labeled with the revision by the controller after the response.

Before/after values come from controller state, not model claims. Predicted visual benefit is explicitly distinguished from verified parameter application. Invocation records in `history.jsonl` include context-key names and unique session identifiers for auditing isolation.

## Continue the existing gada

```powershell
Set-Location 'C:\Projects\blender-refinement-loop'
.\.venv\Scripts\python.exe controller.py --config config.gada.json clear-stop --run runs\gada-bheem
.\.venv\Scripts\python.exe controller.py --config config.gada.json run --run runs\gada-bheem --until-stopped
```

An omitted budget also runs until stopped. To choose a finite budget yourself, pass `--iterations 2`; this performs a final fresh scrutiny after the two attempted improvement rounds. Existing saved scenes are reloaded, not regenerated. Migration preserves all old candidates and revisions and saves `state-before-fresh-mode.json`.

From a second terminal, stop the loop:

```powershell
.\.venv\Scripts\python.exe controller.py stop --run runs\gada-bheem
```

Stop is cooperative; an in-flight request may finish first. The model cannot invoke stop tools. Authentication, quota, and rendering errors can pause execution. Invalid edits, excessive change counts, duplicate states, and technical failures still do not commit.

## Restore a revision yourself

Stop the controller, then run:

```powershell
.\.venv\Scripts\python.exe controller.py --config config.gada.json restore --run runs\gada-bheem --revision 0
```

All later revisions remain on disk. Continuing after a restore allocates a new revision number rather than overwriting later work. Stop flags remain until cleared. The controller retains duplicate-state tracking and technical-failure cooldowns outside the scrutiny agent; no supervisor agent supplies historical feedback in fresh mode.
