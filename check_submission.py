# =============================================================================
# DO NOT EDIT. This kit file is replaced by the original when your submission
# is graded (236767 HW2, kit version 1.1).
# =============================================================================
"""Check an HW2 submission zip before you upload it.

  python check_submission.py HW2_<ID1>_<ID2>.zip     (or HW2_<ID>.zip alone)

The zip holds, at its root (not inside a folder):
  report.pdf
  answers.txt         one line "KEY: text" per key (hw2_core.ANSWER_KEYS)
  results.json        written by python HW2.py --ids ..., never edited by hand
  specs/<name>.json   the specs of the handout's Tbl. 1 (Ex1.json, Ex1_boundary.json, ...)
  code/               this kit and any scripts of yours

The check verifies the file name; the required files; that results.json belongs to the IDs in
the file name and to their assignment (gen_hw2.py); that every spec in specs/ can be read and
matches its record in results.json (the same fingerprint, and one run per seed and value of n;
rerun HW2.py after you change a spec); and that answers.txt has every key exactly once, each
answer on one line of at most 1000 characters. It prints every problem and exits with 0 only if
there are none. Warnings (a spec of Tbl. 1 that is missing, a spec that does not follow its
exercise, a number in answers.txt that is not a number, a blank prediction, a DO-NOT-EDIT file
in code/ that differs from the original kit) do not fail the check, but they can cost points.
A zip that fails this check is not graded and earns 0 points.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import gen_hw2  # noqa: E402
import hw2_core as K  # noqa: E402

NAME_RE = re.compile(r"^HW2_(\d+)(?:_(\d+))?\.zip$")
KIT_CODE = ("gen_hw2.py", "hw2_core.py", "run_exercise.py", "HW2.py", "plots.py", "check_submission.py",
            "make_submission.py", "planners/__init__.py", "planners/prm.py", "planners/rrt.py", "planners/rrtstar.py",
            "robots/__init__.py", "robots/geometry.py", "robots/dot.py", "robots/arm.py")
REQUIRED = ("report.pdf", "answers.txt", "results.json") + tuple(f"code/{f}" for f in KIT_CODE)
JUNK = re.compile(r"(^|/)(__MACOSX|\.DS_Store|Thumbs\.db|desktop\.ini)(/|$)", re.IGNORECASE)
SIZE_WARN_MB = 20


def check(zpath):
    problems, warnings = [], []
    zpath = Path(zpath)
    m = NAME_RE.match(zpath.name)
    if not m:
        problems.append(f"the file name {zpath.name} should be HW2_ID1_ID2.zip (or HW2_ID.zip), "
                        "with nine-digit IDs in increasing order")
        ids = None
    else:
        raw = [x for x in m.groups() if x]
        try:
            ids = gen_hw2.normalize_ids(raw)
            if raw != ids:
                problems.append(f"the IDs in the file name should be nine digits each, in increasing order: "
                                f"HW2_{'_'.join(ids)}.zip")
        except ValueError as exc:
            problems.append(f"the IDs in the file name: {exc}")
            ids = None
    try:
        z = zipfile.ZipFile(zpath)
    except (OSError, zipfile.BadZipFile) as exc:
        return [f"cannot open {zpath} as a zip: {exc}"], warnings
    with z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        junk = [n for n in names if JUNK.search(n)]
        if junk:
            warnings.append(f"system files in the zip (harmless, but leave them out): {', '.join(junk[:5])}")
        names = [n for n in names if not JUNK.search(n)]
        tops = {n.split("/")[0] for n in names}
        if len(tops) == 1 and "/" in names[0] and "report.pdf" not in names:
            problems.append(f"everything is inside the folder {tops.pop()}/: the files must be at the zip's root")
        for f in REQUIRED:
            if f not in names:
                problems.append(f"missing: {f}")
        size = sum(i.file_size for i in z.infolist())
        if size > SIZE_WARN_MB * 2 ** 20:
            warnings.append(f"the zip unpacks to {size / 2 ** 20:.0f} MB; keep it under {SIZE_WARN_MB} MB "
                            "(leave out figures, runs and virtual environments)")
        if "report.pdf" in names and not z.read("report.pdf")[:5].startswith(b"%PDF"):
            problems.append("report.pdf is not a PDF file")
        if "answers.txt" in names:
            try:
                text = z.read("answers.txt").decode("utf-8-sig")
                _, p, w = K.parse_answers(text)
                problems += p
                warnings += w
            except UnicodeDecodeError:
                problems.append("answers.txt is not UTF-8 text")
        res = None
        if "results.json" in names:
            try:
                res = json.loads(z.read("results.json").decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                problems.append(f"results.json is not valid JSON: {exc}")
        spec_files = {n[len("specs/"):-len(".json")]: n for n in names
                      if n.startswith("specs/") and n.endswith(".json") and n.count("/") == 1}
        for nm in sorted(spec_files):
            if nm not in K.SPEC_NAMES:
                warnings.append(f"specs/{nm}.json is not a spec of Tbl. 1 and is not graded")
        if isinstance(res, dict):
            for key in ("ids", "kit_version", "assignment", "specs"):
                if key not in res:
                    problems.append(f"results.json: the key {key} is missing (write it with python HW2.py --ids ...)")
            if ids is not None and res.get("ids") != ids:
                problems.append(f"results.json belongs to the IDs {res.get('ids')}, not to {ids} of the file name")
            if ids is not None and res.get("assignment") != gen_hw2.assignment(ids):
                problems.append("results.json: the assignment does not match gen_hw2.py for these IDs")
            if res.get("kit_version") != K.KIT_VERSION:
                problems.append(f"results.json was written by kit version {res.get('kit_version')}, "
                                f"not {K.KIT_VERSION}: rerun python HW2.py --ids ... with this kit")
            recs = res.get("specs", {}) if isinstance(res.get("specs"), dict) else {}
            asg = gen_hw2.assignment(ids) if ids is not None else None
            for nm in K.SPEC_NAMES:
                f, rec = spec_files.get(nm), recs.get(nm)
                if f is None and rec is None:
                    warnings.append(f"specs/{nm}.json is missing: its script points are 0")
                    continue
                if f is None:
                    problems.append(f"results.json has a record of {nm}, but specs/{nm}.json is not in the zip")
                    continue
                if rec is None:
                    problems.append(f"specs/{nm}.json has no record in results.json: rerun python HW2.py --ids ...")
                    continue
                try:
                    spec = K.normalize(K.spec_from_text(z.read(f).decode("utf-8-sig"), f))
                except (K.SpecError, UnicodeDecodeError) as exc:
                    problems.append(f"{f}: {exc} (fix the spec and rerun HW2.py, or leave it out)")
                    continue
                if rec.get("digest") != K.digest(spec):
                    problems.append(f"{f} changed after results.json was written: rerun python HW2.py --ids ...")
                    continue
                if "variants" not in rec:
                    problems.append(f"results.json: {nm} has no runs")
                    continue
                want = sorted((vi, n or 0, s) for vi, n, s in K.jobs_of(spec))
                got = sorted((vi, r.get("n") or 0, r.get("seed")) for vi, v in enumerate(rec["variants"])
                             for r in v.get("runs", []))
                if want != got:
                    problems.append(f"results.json: the runs of {nm} do not match its spec (rerun python HW2.py)")
                for p in K.check_exercise(nm, spec, asg):
                    warnings.append(f"{nm} does not follow the exercise: {p}")
        code = {n[len("code/"):]: n for n in names if n.startswith("code/")}
        mf = HERE / "MANIFEST.json"
        if mf.is_file():
            files = json.loads(mf.read_text(encoding="utf-8"))["files"]
            diff = [rel for rel, h in files.items() if rel in code
                    and hashlib.sha256(z.read(code[rel]).replace(b"\r\n", b"\n")).hexdigest() != h]
            if diff:
                warnings.append("DO-NOT-EDIT files in code/ differ from the original kit (the grader uses the "
                                "originals): " + ", ".join(diff))
    return problems, warnings


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__)
        return 2
    w = K.kit_warning()
    if w:
        print(w)
    problems, warnings = check(argv[0])
    for x in warnings:
        print(f"WARNING: {x}")
    for x in problems:
        print(f"PROBLEM: {x}")
    if problems:
        print(f"{Path(argv[0]).name} FAILS the check ({len(problems)} problem(s)): it would not be graded.")
        return 1
    print(f"{Path(argv[0]).name} passes the check" + (f" ({len(warnings)} warning(s))." if warnings else "."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
