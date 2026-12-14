# =============================================================================
# DO NOT EDIT. This kit file is replaced by the original when your submission
# is graded (236767 HW2, kit version 1.1).
# =============================================================================
"""Run one spec and print its summary.

  python run_exercise.py specs/Ex1.json [--ids ID1 ID2] [--jobs 8] [--out runs/Ex1.json]

If the file is named like a spec of the handout's Tbl. 1 (Ex1.json, Ex1_boundary.json, ...,
Ex4_boundary.json), the run first lists the ways in which the spec does not follow its exercise
(with --ids, also your personal values: w, q_g, seed offset), and runs it anyway. Any other
file name is an exploration spec: it runs without these checks (its "exercise" and "part" pick
the summary). The runs go to runs/<name>.json (or --out), which plots.py reads with
python plots.py --results runs/<name>.json. Runs use all cores (--jobs to change); the results
do not depend on the number of jobs.

The graded results come from python HW2.py --ids ID1 ID2, which runs every spec in specs/.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import gen_hw2  # noqa: E402
import hw2_core as K  # noqa: E402


def progress(i, n, secs):
    if i == n or i % max(1, n // 20) == 0:
        eta = secs / i * (n - i)
        print(f"\r  {i}/{n} runs, {secs:.0f} s (about {eta:.0f} s to go)   ", end="" if i < n else "\n", flush=True)


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--ids", nargs="+", metavar="ID")
    ap.add_argument("--jobs", type=int, default=None, help="parallel processes (default: all cores)")
    ap.add_argument("--out", help="output file (default: runs/<name>.json)")
    ap.add_argument("--check-only", action="store_true", help="check the spec, do not run it")
    a = ap.parse_args(argv)
    w = K.kit_warning()
    if w:
        print(w)
    path = Path(a.spec)
    name = path.stem
    try:
        spec = K.normalize(K.load_spec(path))
    except K.SpecError as exc:
        print(f"ERROR: {exc}")
        return 2
    asg = None
    if a.ids:
        try:
            asg = gen_hw2.assignment(a.ids)
        except ValueError as exc:
            ap.error(str(exc))
    if name in K.SPEC_NAMES:
        problems = K.check_exercise(name, spec, asg)
        if problems:
            print(f"{path.name} does not follow {name} of the handout:")
            for p in problems:
                print(f"  - {p}")
        else:
            print(f"{path.name} follows {name}" + (" (personal values checked)" if asg else
                                                    " (run with --ids to check your personal values too)"))
    else:
        problems = []
        print(f"{path.name}: an exploration spec (not checked against an exercise)")
    if a.check_only:
        return 1 if problems else 0
    jobs = K.jobs_of(spec)
    print(f"Running {len(jobs)} runs of {len(K.variants(spec))} variant(s) ...", flush=True)
    entry, timing = K.run_spec(spec, a.jobs, progress)
    entry["name"] = name
    entry["problems"] = problems
    entry["timing"] = timing
    print(f"Done in {timing['wall_seconds']:.0f} s with {timing['jobs']} process(es) "
          f"({timing['cpu_seconds']:.0f} s of single-core run time).")
    if timing["wall_seconds"] > K.CAP_SECONDS:
        print(f"WARNING: this spec took more than {K.CAP_SECONDS // 60} min here; the grader's cap is "
              f"{K.CAP_SECONDS // 60} min per spec on the reference machine")
    out = Path(a.out) if a.out else HERE / "runs" / f"{name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    K.write_json(out, entry)
    import plots
    others = {}
    main_file = out.parent / f"{name.split('_')[0]}.json"
    if name.endswith("_boundary") and main_file.is_file():
        try:
            others[name.split("_")[0]] = K.load_results(main_file)
        except Exception:
            pass
    _, lines = plots.summarize(name, entry, others)
    print("\n".join(lines))
    print(f"Runs written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
