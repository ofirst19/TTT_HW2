# =============================================================================
# Kit file (236767 HW2, kit version 1.1).  Runs your specs and writes results.json.
# =============================================================================
"""Run every spec in specs/ and write results.json.

  python HW2.py --ids ID1 [ID2] [--specs specs] [--out results.json] [--only Ex1 ...] [--force] [--jobs 8]

The specs are the eight files of the handout's Tbl. 1: specs/Ex1.json, Ex1_boundary.json, ...,
Ex4_boundary.json (other files in specs/ are listed and left out). For each spec, HW2.py checks
that it follows its exercise and your personal values (gen_hw2.py), lists the problems, runs it,
and records in results.json the spec, its fingerprint, the problems, every run, and the run
time. A spec whose fingerprint and kit version match the existing results.json is not run
again (--force reruns it). results.json is written by this script only: never edit it by hand,
since the grader reruns every spec and compares.

Then it prints the numbers of each exercise (as python plots.py does). Draw the figures with
python plots.py.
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
from run_exercise import progress  # noqa: E402


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ids", nargs="+", required=True, metavar="ID")
    ap.add_argument("--specs", default="specs")
    ap.add_argument("--out", default="results.json")
    ap.add_argument("--only", nargs="+", metavar="NAME", help="run only these specs (e.g. Ex3 Ex3_boundary)")
    ap.add_argument("--force", action="store_true", help="rerun specs even if unchanged")
    ap.add_argument("--jobs", type=int, default=None, help="parallel processes (default: all cores)")
    a = ap.parse_args(argv)
    try:
        asg = gen_hw2.assignment(a.ids)
    except ValueError as exc:
        ap.error(str(exc))
    w = K.kit_warning()
    if w:
        print(w)
    sdir = Path(a.specs)
    if not sdir.is_dir():
        print(f"No folder {sdir}: copy the templates of spec_templates/ there and fill them in")
        return 1
    others = sorted(p.name for p in sdir.iterdir() if p.is_file() and p.suffix == ".json"
                    and p.stem not in K.SPEC_NAMES)
    if others:
        print("Left out (not a spec of Tbl. 1): " + ", ".join(others))
    old = {}
    out = Path(a.out)
    if out.is_file():
        try:
            prev = K.load_results(out)
            if prev.get("ids") == asg["ids"] and prev.get("kit_version") == K.KIT_VERSION:
                old = prev.get("specs", {})
        except Exception:
            print(f"WARNING: cannot read {out}; it is written anew")
    res = K.results_skeleton(asg)
    for name in K.SPEC_NAMES:
        f = sdir / f"{name}.json"
        if not f.is_file():
            continue
        try:
            spec = K.normalize(K.load_spec(f))
        except K.SpecError as exc:
            print(f"{name}: ERROR {exc}")
            res["specs"][name] = {"file": f"specs/{name}.json", "error": str(exc)}
            continue
        problems = K.check_exercise(name, spec, asg)
        for p in problems:
            print(f"{name}: does not follow the exercise: {p}")
        dg = K.digest(spec)
        prev = old.get(name)
        skip = a.only and name not in a.only and name.split("_")[0] not in a.only
        if prev and prev.get("digest") == dg and "variants" in prev and (skip or not a.force):
            prev["problems"] = problems
            res["specs"][name] = prev
            print(f"{name}: unchanged since the last run, kept")
            continue
        if skip:
            print(f"{name}: not run (--only), and no earlier run of this spec to keep")
            continue
        print(f"{name}: running {len(K.jobs_of(spec))} runs ...", flush=True)
        entry, timing = K.run_spec(spec, a.jobs, progress)
        print(f"{name}: done in {timing['wall_seconds']:.0f} s ({timing['cpu_seconds']:.0f} s single-core)")
        if timing["wall_seconds"] > K.CAP_SECONDS:
            print(f"WARNING: {name} took more than {K.CAP_SECONDS // 60} min here; the grader's cap is "
                  f"{K.CAP_SECONDS // 60} min per spec on the reference machine")
        res["specs"][name] = {"file": f"specs/{name}.json", **entry, "problems": problems, "timing": timing}
        K.write_json(out, res)                     # after every spec, so an interrupted run keeps its work
    missing = [n for n in K.SPEC_NAMES if n not in res["specs"]]
    if missing:
        print("Missing specs (copy them from spec_templates/): " + ", ".join(missing))
    K.write_json(out, res)
    print(f"Wrote {out}")
    import plots
    entries = {n: e for n, e in res["specs"].items() if "variants" in e}
    for n in [n for n in K.SPEC_NAMES if n in entries]:
        try:
            print("\n".join(plots.summarize(n, entries[n], entries)[1]))
        except Exception as exc:
            print(f"{n}: cannot summarize ({type(exc).__name__}: {exc})")
    print("Draw the figures with: python plots.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
