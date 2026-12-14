# =============================================================================
# DO NOT EDIT. This kit file is replaced by the original when your submission
# is graded (236767 HW2, kit version 1.1).
# =============================================================================
"""The core of the HW2 kit: specs, their checks, and the runs. Used by run_exercise.py, HW2.py,
plots.py and check_submission.py; you need not call it yourself.

A spec is a JSON file (see spec_templates/ and README.md):

  {"exercise": "Ex1", "part": "main" | "boundary",
   "robot": "dot2" | "dot3" | "arm4",
   "obstacles": [[x0, x1, y0, y1], ...]  (boxes; [x0, x1, y0, y1, z0, z1] for dot3)
                | {"corridor": w}         (the corridor map of Ex1),
   "start": [...], "goal": [...], "goal_radius": 0.02 (a goal disc, Ex4; omit for a goal point),
   "planners": [{"name": "prm" | "rrt" | "rrtstar", ...}, ...],
   "seeds": {"offset": O, "count": K}}    (the seeds O, O + 1, ..., O + K - 1)

Keys that start with "_" are comments. A list in "extend", "p_bias" or "k" gives one variant per
value (a list in each gives every combination). Every run is deterministic given its seed:
  PRM     seed s and sample count n: rng = numpy.random.default_rng([s, n]); one roadmap per
          (s, n), queried at every radius of the spec (so the curves over r or gamma use the
          same samples);
  RRT(*)  rng = default_rng(s) for the uniform samples, coin_rng = default_rng(10**6 + s) for the
          goal coin, so the variants of one seed are paired (planners/rrt.py).
"""
from __future__ import annotations

import copy
import hashlib
import itertools
import json
import math
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

KIT_VERSION = "1.1"
CAP_SECONDS = 600                      # the handout's cap per spec on the reference machine
SPEC_NAMES = ("Ex1", "Ex1_boundary", "Ex2", "Ex2_boundary", "Ex3", "Ex3_boundary", "Ex4", "Ex4_boundary")
FILL = "FILL"

# ------------------------------------------------------------------ the exercises' fixed settings
EX1_KS = (16, 12, 8, 6, 5, 4, 3, 2, 1)
EX1_S, EX1_G = [0.5, 0.25], [0.5, 0.75]
EX1_SEEDS = 40
EX2_NS = [4000, 16000, 64000]
EX2_GAMMAS = [round(0.600 + 0.025 * i, 3) for i in range(37)]
EX2_SG = {2: ([0.2, 0.5], [0.8, 0.5]), 3: ([0.2, 0.5, 0.5], [0.8, 0.5, 0.5])}
EX2_SEEDS = 40
EX3_START = [0.78, -0.78, 0.0, 0.0]
EX3_ETA, EX3_CAP, EX3_SEEDS, EX3_PBIAS = 0.5, 400_000, 40, (0.05, 0.2)
EX4_WALL = [[0.4, 0.6, 0.15, 0.85]]
EX4_S, EX4_G, EX4_GR = [0.1, 0.45], [0.9, 0.45], 0.02
EX4_ETA, EX4_PBIAS, EX4_ITERS, EX4_GAMMA, EX4_SEEDS = 0.05, 0.05, 20000, 1.65, 20
EX4_CHECKPOINTS = [500, 1000, 2000, 5000, 10000, 20000]
COIN_OFFSET = 10 ** 6


def corridor(w):
    """The map of Ex1: a wall 0.3 <= y <= 0.7 with a vertical corridor of width w centred at x = 0.5."""
    return [[0.0, 0.5 - w / 2, 0.3, 0.7], [0.5 + w / 2, 1.0, 0.3, 0.7]]


def ex1_numbers(w):
    """Step 1 of Ex1 for width w: L, rho, m, mu(C_free), sigma, n90."""
    L, rho = 0.5, w / 2
    m = math.ceil(2 * L / rho)
    free = 0.6 + 0.4 * w
    sigma = math.pi / (4 * free)
    n90 = math.ceil(math.log(10 * m) / (sigma * rho ** 2))
    return {"L": L, "rho": rho, "m": m, "free": free, "sigma": sigma, "n90": n90}


def ex1_grid(w):
    n90 = ex1_numbers(w)["n90"]
    return [math.ceil(n90 / k) for k in EX1_KS]


def room():
    from robots.arm import room as _room
    return [list(map(float, b)) for b in _room()]


# ------------------------------------------------------------------ MANIFEST
def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def manifest_diffs(root: Path = HERE):
    """(DO-NOT-EDIT files that differ from MANIFEST.json, files that are missing) under root."""
    mf = HERE / "MANIFEST.json"
    if not mf.is_file():
        return None, None
    files = json.loads(mf.read_text(encoding="utf-8"))["files"]
    diff, missing = [], []
    for rel, h in files.items():
        p = root / rel
        if not p.is_file():
            missing.append(rel)
        elif _sha(p) != h:
            diff.append(rel)
    return diff, missing


def kit_warning():
    diff, missing = manifest_diffs()
    if diff is None:
        return "WARNING: MANIFEST.json is missing, so the kit cannot check its DO-NOT-EDIT files"
    msg = []
    if diff:
        msg.append("WARNING: these DO-NOT-EDIT files differ from the original kit (the grader uses the originals, "
                   "so your results may not reproduce): " + ", ".join(diff))
    if missing:
        msg.append("WARNING: these kit files are missing: " + ", ".join(missing))
    return "\n".join(msg)


# ------------------------------------------------------------------ reading specs
class SpecError(ValueError):
    pass


def _strip_comments(x):
    if isinstance(x, dict):
        return {k: _strip_comments(v) for k, v in x.items() if not str(k).startswith("_")}
    if isinstance(x, list):
        return [_strip_comments(v) for v in x]
    return x


def _fills(x, where=""):
    if isinstance(x, dict):
        return [p for k, v in x.items() for p in _fills(v, f"{where}.{k}" if where else str(k))]
    if isinstance(x, list):
        return [p for i, v in enumerate(x) for p in _fills(v, f"{where}[{i}]")]
    return [where] if x == FILL else []


def load_spec(path) -> dict:
    """The spec of a JSON file, without its comments; raises SpecError."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise SpecError(f"cannot read {path}: {exc}") from None
    return spec_from_text(text, path.name)


def spec_from_text(text, fname="spec") -> dict:
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SpecError(f"{fname} is not valid JSON: {exc}") from None
    if not isinstance(raw, dict):
        raise SpecError(f"{fname} should hold one JSON object")
    spec = _strip_comments(raw)
    left = _fills(spec)
    if left:
        raise SpecError(f"{fname}: replace FILL in " + ", ".join(left))
    return spec


def _num(v, where, integer=False, positive=False):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise SpecError(f"{where} should be a number, got {v!r}")
    if integer and int(v) != v:
        raise SpecError(f"{where} should be an integer, got {v!r}")
    if positive and v <= 0:
        raise SpecError(f"{where} should be positive, got {v!r}")
    return int(v) if integer else float(v)


def _vec(v, where, dim=None):
    if not isinstance(v, list) or not v:
        raise SpecError(f"{where} should be a list of numbers, got {v!r}")
    out = [_num(x, f"{where}[{i}]") for i, x in enumerate(v)]
    if dim is not None and len(out) != dim:
        raise SpecError(f"{where} should have {dim} numbers, got {len(out)}")
    return out


def _listify(v):
    return v if isinstance(v, list) else [v]


def _grid(v, where):
    """A list of numbers, or {"from": a, "to": b, "step": h} (rounded to 6 decimals)."""
    if isinstance(v, dict):
        if set(v) != {"from", "to", "step"}:
            raise SpecError(f'{where} should be a list or {{"from": a, "to": b, "step": h}}')
        a, b, h = (_num(v[k], f"{where}.{k}") for k in ("from", "to", "step"))
        if h <= 0 or b < a:
            raise SpecError(f"{where}: need step > 0 and to >= from")
        k = int(math.floor((b - a) / h + 1e-9))
        return [round(a + i * h, 6) for i in range(k + 1)]
    return [_num(x, f"{where}[{i}]", positive=True) for i, x in enumerate(_listify(v))]


def normalize(spec) -> dict:
    """The canonical form of a spec (numbers as floats, grids expanded); raises SpecError."""
    s = _strip_comments(copy.deepcopy(spec))
    left = _fills(s)
    if left:
        raise SpecError("replace FILL in " + ", ".join(left))
    out = {}
    for key in ("exercise", "part"):
        if key in s:
            out[key] = str(s[key])
    robot = s.get("robot")
    if robot not in ("dot2", "dot3", "arm4"):
        raise SpecError(f'robot should be "dot2", "dot3" or "arm4", got {robot!r}')
    out["robot"] = robot
    dim = {"dot2": 2, "dot3": 3, "arm4": 4}[robot]
    obs = s.get("obstacles", [])
    if isinstance(obs, dict):
        if set(obs) != {"corridor"} or robot != "dot2":
            raise SpecError('obstacles should be a list of boxes, or {"corridor": w} for the dot robot in d = 2')
        w = _num(obs["corridor"], "obstacles.corridor", positive=True)
        out["obstacles"] = {"corridor": w}
    else:
        if not isinstance(obs, list):
            raise SpecError("obstacles should be a list of boxes")
        bdim = 2 * (2 if robot == "arm4" else dim)
        boxes = []
        for i, b in enumerate(obs):
            b = _vec(b, f"obstacles[{i}]", bdim)
            if any(b[2 * k] >= b[2 * k + 1] for k in range(bdim // 2)):
                raise SpecError(f"obstacles[{i}] = {b}: each lower bound must be below its upper bound")
            boxes.append(b)
        out["obstacles"] = boxes
    out["start"] = _vec(s.get("start"), "start", dim)
    out["goal"] = _vec(s.get("goal"), "goal", dim)
    if "goal_radius" in s and s["goal_radius"] not in (None, 0):
        out["goal_radius"] = _num(s["goal_radius"], "goal_radius", positive=True)
    planners = s.get("planners")
    if not isinstance(planners, list) or not planners:
        raise SpecError("planners should be a non-empty list")
    out["planners"] = [_norm_planner(p, f"planners[{i}]", robot) for i, p in enumerate(planners)]
    seeds = s.get("seeds")
    if not isinstance(seeds, dict) or set(seeds) != {"offset", "count"}:
        raise SpecError('seeds should be {"offset": O, "count": K}')
    out["seeds"] = {"offset": _num(seeds["offset"], "seeds.offset", integer=True),
                    "count": _num(seeds["count"], "seeds.count", integer=True, positive=True)}
    if out["seeds"]["offset"] < 0:
        raise SpecError("seeds.offset should be at least 0")
    if out["seeds"]["offset"] + out["seeds"]["count"] > COIN_OFFSET:
        raise SpecError(f"seeds should stay below {COIN_OFFSET} (the goal coin uses the seeds above it)")
    if any(p["name"] == "rrtstar" for p in out["planners"]) and "goal_radius" not in out:
        raise SpecError("RRT* needs a goal disc (goal_radius)")
    return out


def _norm_planner(p, where, robot):
    if not isinstance(p, dict):
        raise SpecError(f"{where} should be an object")
    name = p.get("name")
    if name == "prm":
        if robot == "arm4":
            raise SpecError(f"{where}: the kit's PRM is for the dot robot")
        q = {"name": "prm", "n": [_num(x, f"{where}.n", integer=True, positive=True) for x in _listify(p.get("n"))]}
        if ("r" in p) == ("gamma" in p):
            raise SpecError(f'{where}: give exactly one of "r" (radii) and "gamma" (r = gamma n^(-1/d))')
        if "r" in p:
            q["r"] = _grid(p["r"], f"{where}.r")
        else:
            q["gamma"] = _grid(p["gamma"], f"{where}.gamma")
        rst = p.get("r_st", "r")
        if rst not in ("r", "log"):
            rst = _num(rst, f"{where}.r_st", positive=True)
        q["r_st"] = rst
        extra = set(p) - {"name", "n", "r", "gamma", "r_st"}
        if extra:
            raise SpecError(f"{where}: unknown key(s) {', '.join(sorted(extra))}")
        return q
    if name in ("rrt", "rrtstar"):
        q = {"name": name}
        q["extend"] = [str(e) for e in _listify(p.get("extend"))]
        if any(e not in ("E1", "E2") for e in q["extend"]):
            raise SpecError(f'{where}.extend should be "E1", "E2" or a list of them')
        q["p_bias"] = [_num(x, f"{where}.p_bias") for x in _listify(p.get("p_bias"))]
        if any(not 0 <= x < 1 for x in q["p_bias"]):
            raise SpecError(f"{where}.p_bias should be in [0, 1)")
        q["eta"] = _num(p.get("eta"), f"{where}.eta", positive=True)
        stop = p.get("stop", "goal" if name == "rrt" else "iterations")
        if stop not in ("goal", "iterations") or (name == "rrtstar" and stop != "iterations"):
            raise SpecError(f'{where}.stop should be "goal" (RRT only) or "iterations"')
        q["stop"] = stop
        if stop == "goal":
            q["max_checks"] = _num(p.get("max_checks"), f"{where}.max_checks", integer=True, positive=True)
        else:
            q["iterations"] = _num(p.get("iterations"), f"{where}.iterations", integer=True, positive=True)
            cps = [_num(x, f"{where}.checkpoints", integer=True, positive=True)
                   for x in _listify(p.get("checkpoints", q["iterations"]))]
            if cps != sorted(set(cps)) or cps[-1] > q["iterations"]:
                raise SpecError(f"{where}.checkpoints should increase and end at most at iterations")
            q["checkpoints"] = cps
        allowed = {"name", "extend", "p_bias", "eta", "stop", "max_checks", "iterations", "checkpoints"}
        if name == "rrtstar":
            if robot == "arm4":
                raise SpecError(f"{where}: the kit runs RRT* on the dot robot only")
            q["gamma_prime"] = _num(p.get("gamma_prime", EX4_GAMMA), f"{where}.gamma_prime", positive=True)
            ks = _listify(p.get("k"))
            q["k"] = [None if k is None else _num(k, f"{where}.k", integer=True, positive=True) for k in ks]
            allowed |= {"gamma_prime", "k"}
        extra = set(p) - allowed
        if extra:
            raise SpecError(f"{where}: unknown key(s) {', '.join(sorted(extra))}")
        return q
    raise SpecError(f'{where}.name should be "prm", "rrt" or "rrtstar", got {name!r}')


def canonical_json(spec) -> str:
    return json.dumps(spec, sort_keys=True, separators=(",", ":"))


def digest(spec) -> str:
    return hashlib.sha256(canonical_json(spec).encode()).hexdigest()


def boxes_of(spec):
    obs = spec["obstacles"]
    return corridor(obs["corridor"]) if isinstance(obs, dict) else obs


def make_robot(spec):
    from robots import Arm, Dot
    if spec["robot"] == "arm4":
        return Arm(boxes_of(spec))
    return Dot(int(spec["robot"][-1]), boxes_of(spec))


# ------------------------------------------------------------------ variants and jobs
def variants(spec):
    """One dict per variant: a planner with single values, and its label."""
    out = []
    for p in spec["planners"]:
        if p["name"] == "prm":
            v = dict(p)
            v["label"] = "PRM"
            out.append(v)
            continue
        keys = ["extend", "p_bias"] + (["k"] if p["name"] == "rrtstar" else [])
        for combo in itertools.product(*(p[k] for k in keys)):
            v = dict(p)
            v.update(zip(keys, combo))
            lab = ("RRT*" if p["name"] == "rrtstar" else "RRT") + f" {v['extend']} p_bias={v['p_bias']:g}"
            if p["name"] == "rrtstar" and v["k"] is not None:
                lab += f" k={v['k']}"
            v["label"] = lab
            out.append(v)
    return out


def radii(v, n, d):
    """The PRM radii of variant v at n samples, and the matching start/goal radii."""
    rs = v["r"] if "r" in v else [gm * n ** (-1 / d) for gm in v["gamma"]]
    if v["r_st"] == "r":
        rst = list(rs)
    elif v["r_st"] == "log":
        rst = [math.log(n) ** (1 / (d - 1)) * n ** (-1 / d)] * len(rs)
    else:
        rst = [v["r_st"]] * len(rs)
    return rs, rst


def jobs_of(spec):
    seeds = range(spec["seeds"]["offset"], spec["seeds"]["offset"] + spec["seeds"]["count"])
    out = []
    for vi, v in enumerate(variants(spec)):
        if v["name"] == "prm":
            out += [(vi, n, s) for n in v["n"] for s in seeds]
        else:
            out += [(vi, None, s) for s in seeds]
    return out


_CACHE = {}


def run_job(arg):
    """One run: (canonical spec JSON, variant index, n or None, seed) -> (variant, n, seed, record)."""
    import numpy as np
    from planners import PRM, run_rrt, run_rrtstar
    sj, vi, n, seed = arg
    if sj not in _CACHE:
        spec = json.loads(sj)
        _CACHE.clear()
        _CACHE[sj] = (spec, variants(spec))
    spec, vs = _CACHE[sj]
    v = vs[vi]
    robot = make_robot(spec)
    gr = spec.get("goal_radius", 0.0)
    t = time.perf_counter()
    if v["name"] == "prm":
        d = robot.dim
        rs, rst = radii(v, n, d)
        prm = PRM(robot, n, np.random.default_rng([seed, n]), r_max=max(rs))
        res = [prm.query(r, spec["start"], spec["goal"], q) for r, q in zip(rs, rst)]
        rec = {"n": n, "seed": seed, "success": [int(x["success"]) for x in res], "share": [x["share"] for x in res]}
    else:
        rng, coin = np.random.default_rng(seed), np.random.default_rng(COIN_OFFSET + seed)
        common = dict(goal_radius=gr)
        if v["name"] == "rrt":
            r = run_rrt(robot, spec["start"], spec["goal"], v["extend"], v["p_bias"], v["eta"], rng, coin,
                        stop=v["stop"], max_checks=v.get("max_checks", 0), iterations=v.get("iterations"),
                        checkpoints=v.get("checkpoints", ()), **common)
        else:
            r = run_rrtstar(robot, spec["start"], spec["goal"], v["extend"], v["p_bias"], v["eta"], rng, coin,
                            iterations=v["iterations"], checkpoints=v["checkpoints"], gamma_prime=v["gamma_prime"],
                            k=v["k"], **common)
        rec = {"seed": seed, **r}
    return vi, n, seed, rec, time.perf_counter() - t


def default_jobs():
    return max(1, os.cpu_count() or 1)


def run_spec(spec, jobs=None, progress=None):
    """Run every job of a (normalized) spec, in parallel; returns the result entry of the spec."""
    sj = canonical_json(spec)
    todo = jobs_of(spec)
    # the heaviest jobs first, so the pool stays busy
    todo.sort(key=lambda j: -(j[1] or 0))
    args = [(sj, vi, n, s) for vi, n, s in todo]
    jobs = default_jobs() if jobs is None else max(1, int(jobs))
    t0 = time.perf_counter()
    done = []
    if jobs == 1 or len(args) == 1:
        for i, a in enumerate(args):
            done.append(run_job(a))
            if progress:
                progress(i + 1, len(args), time.perf_counter() - t0)
    else:
        import multiprocessing as mp
        os.environ.setdefault("OMP_NUM_THREADS", "1")
        with mp.get_context("spawn").Pool(min(jobs, len(args))) as pool:
            for i, r in enumerate(pool.imap_unordered(run_job, args, chunksize=1)):
                done.append(r)
                if progress:
                    progress(i + 1, len(args), time.perf_counter() - t0)
    wall = time.perf_counter() - t0
    vs = variants(spec)
    entry = {"digest": digest(spec), "spec": spec, "variants": []}
    for vi, v in enumerate(vs):
        runs = sorted((r for r in done if r[0] == vi), key=lambda r: ((r[1] or 0), r[2]))
        entry["variants"].append({"label": v["label"], "planner": {k: x for k, x in v.items() if k != "label"},
                                  "runs": [r[3] for r in runs]})
    timing = {"wall_seconds": round(wall, 1), "cpu_seconds": round(sum(r[4] for r in done), 1), "jobs": jobs}
    return entry, timing


# ------------------------------------------------------------------ the exercises' checks
def _close(a, b, tol=1e-9):
    return abs(a - b) <= tol


def _vclose(a, b, tol=1e-9):
    return isinstance(a, list) and len(a) == len(b) and all(_close(x, y, tol) for x, y in zip(a, b))


def _boxes_equal(a, b):
    return len(a) == len(b) and all(_vclose(x, y) for x, y in zip(a, b))


def check_exercise(name, spec, asg=None):
    """Problems of a normalized spec against the exercise its file name names (Tbl. 1 of the
    handout). asg: the pair's assignment (gen_hw2.assignment), or None to skip the personal
    values. Returns a list of strings (empty if the spec follows the exercise)."""
    P = []
    ex, part = name.split("_")[0], "boundary" if name.endswith("_boundary") else "main"
    if spec.get("exercise") != ex or spec.get("part", "main") != part:
        P.append(f'the file {name}.json should hold "exercise": "{ex}" and "part": "{part}"')
    seeds = spec["seeds"]
    if asg is not None and seeds["offset"] != asg["seed_offset"]:
        P.append(f"seeds.offset is {seeds['offset']}, but your seed offset is {asg['seed_offset']} (gen_hw2.py)")
    pl = spec["planners"]

    def need(cond, msg):
        if not cond:
            P.append(msg)

    if ex == "Ex1":
        need(spec["robot"] == "dot2", 'robot should be "dot2"')
        obs = spec["obstacles"]
        w = obs.get("corridor") if isinstance(obs, dict) else None
        need(w is not None, 'obstacles should be {"corridor": w}')
        if w is not None and asg is not None:
            need(_close(w, asg["w"]), f"the corridor width is {w}, but yours is {asg['w']} (gen_hw2.py)")
        need(_vclose(spec["start"], EX1_S) and _vclose(spec["goal"], EX1_G), "start and goal should be those of Ex1")
        need(len(pl) == 1 and pl[0]["name"] == "prm", "Ex1 runs one planner, the PRM")
        need(seeds["count"] == EX1_SEEDS, f"Ex1 uses {EX1_SEEDS} seeds")
        if w is not None and len(pl) == 1 and pl[0]["name"] == "prm":
            p = pl[0]
            rho = w / 2
            need(p["r_st"] == "r", 'Ex1 connects s and g as the samples ("r_st": "r")')
            need("r" in p and len(p.get("r", [])) == 1, 'Ex1 gives one radius ("r": value)')
            r = p.get("r", [None])[0]
            if part == "main":
                need(r is not None and _close(r, 1.5 * rho), "Ex1, step 3, uses the radius r = 3 rho / 2")
                need(p["n"] == ex1_grid(w), "n should be ceil(n90 / k) for k = 16, 12, 8, 6, 5, 4, 3, 2, 1, "
                                            "in this order, with the n90 of your width (step 1)")
            else:
                need(p["n"] == [ex1_numbers(w)["n90"]], "Ex1, step 6, keeps n = N, the n90 of your width (step 1)")
                need(r is not None and 0 < r < 1.5 * rho - 1e-12, "Ex1, step 6, uses a radius r < 3 rho / 2")
    elif ex == "Ex2":
        d = 3 if part == "boundary" else 2
        need(spec["robot"] == f"dot{d}", f'robot should be "dot{d}"')
        need(spec["obstacles"] == [], "Ex2 has no obstacles")
        s, g = EX2_SG[d]
        need(_vclose(spec["start"], s) and _vclose(spec["goal"], g), "start and goal should be those of Ex2")
        need(len(pl) == 1 and pl[0]["name"] == "prm", "Ex2 runs one planner, the PRM")
        need(seeds["count"] == EX2_SEEDS, f"Ex2 uses {EX2_SEEDS} seeds")
        if len(pl) == 1 and pl[0]["name"] == "prm":
            p = pl[0]
            need(p["n"] == EX2_NS, "n should be [4000, 16000, 64000]")
            need("gamma" in p and _vclose(p.get("gamma", []), EX2_GAMMAS, 1e-6),
                 "gamma should be 0.600, 0.625, ..., 1.500")
            need(p["r_st"] == "log", 'Ex2 connects s and g within (ln n)^(1/(d-1)) n^(-1/d) ("r_st": "log")')
    elif ex == "Ex3":
        need(spec["robot"] == "arm4", 'robot should be "arm4"')
        if part == "main":
            need(isinstance(spec["obstacles"], list) and _boxes_equal(spec["obstacles"], room()),
                 "Ex3, step 2, runs on the room map")
        else:
            need(isinstance(spec["obstacles"], list) and not _boxes_equal(spec["obstacles"], room()),
                 "Ex3, step 5, changes the map")
        need(_vclose(spec["start"], EX3_START), "start should be q_s = (0.78, -0.78, 0, 0)")
        if asg is not None:
            need(_vclose(spec["goal"], asg["q_g"]), f"goal should be your q_g = {asg['q_g']} (gen_hw2.py)")
        need("goal_radius" not in spec, "Ex3 has a goal configuration, not a goal disc")
        need(seeds["count"] == EX3_SEEDS, f"Ex3 uses {EX3_SEEDS} seeds")
        need(len(pl) == 1 and pl[0]["name"] == "rrt", "Ex3 runs one planner block, RRT")
        if len(pl) == 1 and pl[0]["name"] == "rrt":
            p = pl[0]
            need(sorted(p["extend"]) == (["E1", "E2"] if part == "main" else ["E1"]),
                 'extend should be ["E1", "E2"]' if part == "main" else 'Ex3, step 5, runs E1 only ("extend": "E1")')
            need(sorted(p["p_bias"]) == list(EX3_PBIAS) and len(p["p_bias"]) == 2, "p_bias should be [0.05, 0.2]")
            need(_close(p["eta"], EX3_ETA), "eta should be 0.5")
            need(p["stop"] == "goal" and p.get("max_checks") == EX3_CAP,
                 'Ex3 stops at the first solution or after 400,000 checks ("stop": "goal", "max_checks": 400000)')
        if part == "boundary" and not P:
            robot = make_robot(spec)
            need(robot.valid(spec["start"]), "q_s is not valid on your map")
            need(robot.valid(spec["goal"]), "q_g is not valid on your map")
    elif ex == "Ex4":
        need(spec["robot"] == "dot2", 'robot should be "dot2"')
        need(isinstance(spec["obstacles"], list) and _boxes_equal(spec["obstacles"], EX4_WALL),
             "obstacles should be the wall of Ex4")
        need(_vclose(spec["start"], EX4_S) and _vclose(spec["goal"], EX4_G)
             and _close(spec.get("goal_radius", 0), EX4_GR), "start, goal and goal_radius should be those of Ex4")
        need(seeds["count"] == EX4_SEEDS, f"Ex4 uses {EX4_SEEDS} seeds")
        names = sorted(p["name"] for p in pl)
        need(names == (["rrt", "rrtstar"] if part == "main" else ["rrtstar"]),
             "Ex4, step 2, runs RRT and RRT*" if part == "main" else "Ex4, step 5, runs RRT* only")
        for p in pl:
            need(p["extend"] == ["E2"] and _close(p["eta"], EX4_ETA) and p["p_bias"] == [EX4_PBIAS],
                 f"{p['name']}: Ex4 uses E2, eta = 0.05 and p_bias = 0.05")
            need(p["stop"] == "iterations" and p.get("iterations") == EX4_ITERS
                 and p.get("checkpoints") == EX4_CHECKPOINTS,
                 f"{p['name']}: Ex4 runs 20,000 iterations with the checkpoints 500, 1000, 2000, 5000, 10000, 20000")
            if p["name"] == "rrtstar":
                need(_close(p["gamma_prime"], EX4_GAMMA), "RRT*: gamma_prime should be 1.65")
                if part == "main":
                    need(p["k"] == [None], 'RRT*, step 2, uses the radius ("k": null)')
                else:
                    need(len(p["k"]) == 1 and p["k"][0] is not None, "RRT*, step 5, uses one fixed k")
    else:
        P.append(f"{name} is not a spec of Tbl. 1")
    return P


# ------------------------------------------------------------------ results.json
def results_skeleton(asg):
    return {"ids": asg["ids"], "kit_version": KIT_VERSION, "assignment": asg, "specs": {}}


def load_results(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, indent=1) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ answers.txt
ANSWER_KEYS = ("Ex1.L", "Ex1.rho", "Ex1.m", "Ex1.sigma", "Ex1.n90", "Ex1.prediction", "Ex1.mechanism", "Ex1.question",
               "Ex2.prediction", "Ex2.gamma_hat", "Ex2.degree", "Ex2.mechanism", "Ex2.question",
               "Ex3.prediction", "Ex3.mechanism", "Ex3.question",
               "Ex4.prediction", "Ex4.mechanism", "Ex4.question")
NUMERIC_KEYS = ("Ex1.L", "Ex1.rho", "Ex1.m", "Ex1.sigma", "Ex1.n90", "Ex2.gamma_hat", "Ex2.degree")
MAX_ANSWER = 1000                       # characters per answer


def answer_is_blank(v) -> bool:
    return v is None or v.strip() in ("", "-")


def parse_answers(text):
    """(answers {key: text}, problems, warnings) of an answers.txt."""
    answers, problems, warnings = {}, [], []
    for i, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        key, sep, val = s.partition(":")
        key = key.strip()
        if not sep:
            problems.append(f"answers.txt line {i}: expected 'KEY: text', got {s[:60]!r}")
            continue
        if key not in ANSWER_KEYS:
            problems.append(f"answers.txt line {i}: unknown key {key!r}")
            continue
        if key in answers:
            problems.append(f"answers.txt: the key {key} appears more than once (line {i})")
            continue
        val = val.strip()
        if len(val) > MAX_ANSWER:
            problems.append(f"answers.txt: {key} has {len(val)} characters (at most {MAX_ANSWER})")
        answers[key] = val
    for k in ANSWER_KEYS:
        if k not in answers:
            problems.append(f"answers.txt: the key {k} is missing")
    for k in NUMERIC_KEYS:
        v = answers.get(k)
        if not answer_is_blank(v):
            try:
                float(v.replace(",", ""))
            except ValueError:
                warnings.append(f"answers.txt: {k} should be a number alone (the script reads it), got {v!r}")
    for e in ("Ex1", "Ex2", "Ex3", "Ex4"):
        if answer_is_blank(answers.get(f"{e}.prediction")) and any(
                not answer_is_blank(answers.get(f"{e}.{k}")) for k in ("mechanism", "question")):
            warnings.append(f"answers.txt: {e}.prediction is blank, so both written answers of {e} earn 0")
    return answers, problems, warnings
