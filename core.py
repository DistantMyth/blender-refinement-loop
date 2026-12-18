"""Deterministic policy and durable revision storage. No model code runs here."""
import hashlib
import json
import math
import os
from pathlib import Path

BOUNDS = {
    'seat_width': (0.5, 1.8), 'seat_depth': (0.5, 1.6),
    'seat_height': (0.35, 1.0), 'seat_thickness': (0.04, 0.18),
    'back_height': (0.35, 1.3), 'leg_thickness': (0.035, 0.16),
    'back_width': (0.45, 1.8), 'roughness': (0.1, 0.95),
}
DEFAULT = dict(seat_width=1.35, seat_depth=0.85, seat_height=0.55,
               seat_thickness=0.12, back_height=0.55, leg_thickness=0.12,
               back_width=1.3, roughness=0.5)
TARGET = dict(seat_width=0.95, seat_depth=0.95, seat_height=0.65,
              seat_thickness=0.07, back_height=0.95, leg_thickness=0.065,
              back_width=0.95, roughness=0.5)

def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    with temp.open('w', encoding='utf-8') as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, path)

def digest(params):
    return hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()

def validate(proposal, revision, params):
    if not isinstance(proposal, dict) or set(proposal) != {'base_revision', 'issue_id', 'operations'}:
        raise ValueError('Proposal must contain exactly base_revision, issue_id, operations')
    if type(proposal['base_revision']) is not int or proposal['base_revision'] != revision:
        raise ValueError('Stale revision')
    issue = proposal['issue_id']
    if issue not in BOUNDS:
        raise ValueError('Issue ID must be a canonical parameter name')
    ops = proposal['operations']
    if not isinstance(ops, list) or not 1 <= len(ops) <= 3:
        raise ValueError('One to three operations allowed per candidate')
    result = dict(params)
    touched = set()
    for op in ops:
        if not isinstance(op, dict) or set(op) != {'type', 'target', 'value'} or op['type'] != 'set_parameter':
            raise ValueError('Only set_parameter operations are supported')
        target, value = op['target'], op['value']
        if target not in BOUNDS or target in touched:
            raise ValueError('Unknown or duplicate parameter')
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError('Value must be a finite number')
        lo, hi = BOUNDS[target]
        if not lo <= value <= hi:
            raise ValueError('Parameter outside bounds')
        if abs(value - params[target]) > (hi - lo) * 0.25 + 1e-9:
            raise ValueError('Single step exceeds 25% of parameter range')
        if value == params[target]:
            raise ValueError('No-op edit')
        result[target] = round(value, 5)
        touched.add(target)
    if issue not in touched:
        raise ValueError('Selected issue must be addressed')
    return result

class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def load(self):
        return json.loads((self.root / 'state.json').read_text(encoding='utf-8'))

    def save(self, state):
        atomic_json(self.root / 'state.json', state)

    def event(self, kind, **data):
        with (self.root / 'history.jsonl').open('a', encoding='utf-8') as f:
            f.write(json.dumps({'kind': kind, **data}, allow_nan=False) + '\n')
            f.flush()
            os.fsync(f.fileno())

    def initialize(self, params=DEFAULT):
        if (self.root / 'state.json').exists():
            raise ValueError('Run already exists; use resume')
        state = dict(revision=0, params=dict(params), attempt=0, seen=[digest(params)],
                     failures={}, cooldown={}, rejects=0, supervisor_count=0,
                     status='ready', checkpoint='revisions/000000/scene.blend')
        self.save(state)
        return state

def eligible(state):
    return [k for k in BOUNDS if state['cooldown'].get(k, 0) <= state['attempt']]

def failed(state, issue):
    state['rejects'] += 1
    state['failures'][issue] = state['failures'].get(issue, 0) + 1
    if state['failures'][issue] >= 3:
        state['cooldown'][issue] = state['attempt'] + 5
        state['failures'][issue] = 0

class RunLock:
    """OS releases the lock after a crash; the lock file itself can remain."""
    def __init__(self, root):
        self.path = Path(root) / '.controller.lock'
    def __enter__(self):
        self.file = self.path.open('a+b')
        self.file.seek(0)
        self.file.write(b'0')
        self.file.flush()
        self.file.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.file.close()
            raise RuntimeError('Another controller owns this run')
        return self
    def __exit__(self, *args):
        self.file.close()
