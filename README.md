# HW2 kit: Sampling-based Motion Planning (236767, Winter 2026-27)

In HW2 you do not write a planner. The kit holds the planners of Lectures 4 and 5, and you use them to turn four results from class into curves, one exercise per result (Ex1 to Ex4). For each exercise you fill a *spec*, a JSON file that says what to run, run it, and read the curve. The handout (HW2.pdf) is the authority on the items, points, and deadlines; this file explains how to run the kit (version 1.1).

## What is in the kit

| File | What it does | May you edit it? |
| --- | --- | --- |
| `planners/prm.py` | The r-disk PRM (Ex1, Ex2); records success and the largest component's share. | No (DO NOT EDIT) |
| `planners/rrt.py` | RRT with goal biasing and the extend rules E1 and E2 (Ex3, Ex4). | No (DO NOT EDIT) |
| `planners/rrtstar.py` | RRT\* with the capped radius, or a fixed number k of nearest vertices (Ex4). | No (DO NOT EDIT) |
| `robots/` | The dot robot (`dot.py`), the 4-DOF arm (`arm.py`), and their geometry (`geometry.py`). | No (DO NOT EDIT) |
| `gen_hw2.py` | Your corridor width w (Ex1), goal configuration q_g (Ex3), and seed offset. | No (DO NOT EDIT) |
| `run_exercise.py` | Runs one spec and prints its summary. | No (DO NOT EDIT) |
| `HW2.py` | Runs every spec in `specs/` and writes `results.json`. | No need |
| `plots.py` | Draws the figures of each exercise and prints the numbers the exercises ask for. | No (DO NOT EDIT; copy it to change a figure) |
| `hw2_core.py` | Specs, their checks, and the runs (used by the tools above). | No (DO NOT EDIT) |
| `spec_templates/` | One template per spec of the handout's Tbl. 1, with the fields you fill. | Copy them to `specs/` |
| `specs/` | Your specs. | Yes: this is where your work goes |
| `answers.txt` | A skeleton of your written answers (one line per key). | Yes: fill it in |
| `report_template.tex` | The report template: the AI-use box and one section per exercise. | Yes: write your report in it |
| `check_submission.py` | Checks your zip before you upload it. | No (DO NOT EDIT) |
| `make_submission.py` | Builds your zip and runs `check_submission.py` on it. | No need |
| `requirements.txt` | The pinned packages of the grading sandbox. | No |
| `MANIFEST.json` | The SHA-256 fingerprints of the original DO-NOT-EDIT files. | No (DO NOT EDIT) |

Files marked DO NOT EDIT are replaced by the originals when your submission is graded, the planners included. Read them, and copy a planner into a script of your own to experiment. The tools compare the DO-NOT-EDIT files with `MANIFEST.json` and warn (and still run) when one differs: your results would then come from the edited file, while the grader uses the original.

## Setup

Use Python 3.12, the version of the grading sandbox.

```
python -m venv .venv                                     (Windows: py -3.12 -m venv .venv)
source .venv/bin/activate                                (Linux, macOS)
pip install -r requirements.txt
```

On Windows, call the environment's Python directly (`.venv\Scripts\python.exe HW2.py ...`) and keep the path of the kit folder short (for example `C:\hw2\kit`). The sandbox has exactly numpy, scipy, and matplotlib, at the versions in `requirements.txt`.

In all commands, `ID1 ID2` are the IDs of the pair (a student working alone passes one ID), each as its own argument: `--ids 123456789 987654321`.

## The workflow

```
python gen_hw2.py --ids ID1 ID2                  your w, q_g and seed offset
copy spec_templates\Ex1.json specs\Ex1.json      (cp on Linux, macOS), then replace every FILL
python run_exercise.py specs/Ex1.json --ids ID1 ID2     check and run one spec, print its numbers
python HW2.py --ids ID1 ID2                      run every spec in specs/, write results.json
python plots.py                                  figures in figs/, numbers printed and in figs/numbers.json
python make_submission.py --ids ID1 ID2          build HW2_ID1_ID2.zip and check it
```

`run_exercise.py` and `HW2.py` first list the ways in which a spec does not follow its exercise (with `--ids`, also your personal values), and run it anyway. Fix every item: a spec that does not follow its exercise earns no script points. `HW2.py` reruns only the specs that changed since the last `results.json` (`--force` reruns all, `--only Ex3` only some). Write each prediction (in `answers.txt`, and the sketch for the report) **before** you run its spec.

## Specs

A spec is a JSON object. Keys that start with `_` are comments (the templates explain each field in one).

| Key | Meaning |
| --- | --- |
| `exercise`, `part` | `"Ex1"` ... `"Ex4"`, and `"main"` (the run step) or `"boundary"` (the break-it step, or Ex2's step 5) |
| `robot` | `"dot2"` (the unit square), `"dot3"` (the unit cube), `"arm4"` (the 4-DOF arm) |
| `obstacles` | a list of boxes, `[x0, x1, y0, y1]` (with `z0, z1` in `dot3`), open sets; or `{"corridor": w}`, the map of Ex1 |
| `start`, `goal` | configurations; `goal_radius` makes the goal a disc (Ex4) |
| `planners` | a list of planner blocks, below |
| `seeds` | `{"offset": O, "count": K}`: the seeds O, O + 1, ..., O + K - 1, where O is your seed offset |

Planner blocks:

- `{"name": "prm", "n": [...], "r": radius or [radii] | "gamma": [...], "r_st": "r" | "log" | radius}`. One roadmap of n samples per seed, queried at every radius: `r` gives radii, `gamma` gives r = gamma n^(-1/d) (a list, or `{"from": a, "to": b, "step": h}`). `r_st` is the radius within which s and g connect to the samples: `"r"` the same radius, `"log"` the radius (ln n)^(1/(d-1)) n^(-1/d) of Ex2.
- `{"name": "rrt", "extend": "E1" | "E2" | [...], "p_bias": p or [...], "eta": step, "stop": "goal", "max_checks": cap}` runs until the goal is added or the checks reach the cap; with `"stop": "iterations", "iterations": N, "checkpoints": [...]` it runs N iterations and records the best cost at each checkpoint.
- `{"name": "rrtstar", ... as rrt with "stop": "iterations" ..., "gamma_prime": 1.65, "k": null | k}`: `k: null` considers the vertices within min{r(|V|), eta}; an integer k the k nearest vertices.

A list in `extend`, `p_bias` or `k` gives one variant per value, and lists in several give every combination; the variants of one seed are paired (below).

Any other file (not named like a spec of Tbl. 1) is an *exploration* spec: `run_exercise.py` runs it without the checks, which is how you try a variant (for example Ex1 step 5 or Ex3 step 4) or rehearse for Q2. `HW2.py` ignores such files.

## Determinism and seeds

Every run is deterministic given its seed, so the grader's rerun reproduces your `results.json` exactly; the number of parallel processes (`--jobs`) does not matter.

- **PRM.** Seed s and sample count n give the samples (`numpy.random.default_rng([s, n])`). One roadmap answers every radius of the spec, so for one seed the curve over r or gamma uses the same samples, exactly as if a fresh PRM were built for each radius with those samples.
- **RRT and RRT\*.** Seed s draws the uniform samples (`default_rng(s)`), and seed 10^6 + s the goal coin and the points of the goal disc. So two runs that differ only in `p_bias` (or E1 against E2) see the same sequence of uniform samples: they are *paired*.

## The robots and planners in brief

- **Dot robot.** A point in [0, 1]^d among open boxes; touching a box is allowed. Edges are checked exactly (no resolution). The RRTs count *edge checks*.
- **4-DOF arm.** Links 80, 70, 40, 40 from the base at (0, 0), joints in [-pi, pi], Euclidean distance on configurations (no wrap-around). Valid: every joint in [0, 300]^2, no two non-adjacent links intersect, no link meets an obstacle's interior. An edge is checked at configurations at most 0.05 rad apart, in order from x_near, up to the first invalid one. The RRT counts *configuration checks* (each checked configuration counts one, including x_rand under E1 and x_new under E2).
- **PRM** (`planners/prm.py`), **RRT** (`planners/rrt.py`), **RRT\*** (`planners/rrtstar.py`): each file's docstring states exactly what it does.
- **RRT\* radius.** min{r(|V|), eta} with r(i) = gamma' (log i / i)^(1/(d+1)), the corrected radius of Lecture 5 (Solovey et al. 2020); the kit uses gamma' = 1.65 for the map of Ex4 (Ex4, step 4 asks why this value is allowed).

## Run time

Each spec must run within 10 minutes on the grader's reference machine. The tools use all cores; on a laptop with 8 or more cores every spec of the handout takes at most a few minutes. Ex3 (the arm) and Ex4 (RRT\*) are the slowest. The tools print the wall time and the single-core run time of every spec, and warn above 10 minutes.

## Submission

`python make_submission.py --ids ID1 ID2` builds `HW2_ID1_ID2.zip` with `report.pdf`, `answers.txt`, `results.json`, the specs of Tbl. 1 from `specs/`, and `code/` (the kit and your scripts), then runs `python check_submission.py HW2_ID1_ID2.zip`. A zip that fails the check is not graded and earns 0 points.
