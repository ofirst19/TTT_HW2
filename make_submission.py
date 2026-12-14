# =============================================================================
# Kit file (236767 HW2, kit version 1.1).  Builds your submission zip.
# =============================================================================
"""Build HW2_<ID1>_<ID2>.zip (or HW2_<ID>.zip) and run check_submission.py on it.

  python make_submission.py --ids ID1 [ID2] [--report report.pdf] [--results results.json]
                            [--answers answers.txt] [--specs specs] [--out .]

Run it from the kit folder (where you ran python HW2.py). The zip gets, at its root:
  report.pdf          from --report (default ./report.pdf)
  answers.txt         from --answers (default ./answers.txt)
  results.json        from --results (default ./results.json), as HW2.py wrote it
  specs/<name>.json   the specs of Tbl. 1 found in --specs (default ./specs); other files there
                      are listed and left out
  code/               every .py and .ipynb file of this kit folder and its subfolders, without
                      virtual environments, caches, and the folders specs/, spec_templates/,
                      runs/, figs/, code/ and submission/ (the run lists the scripts it leaves out)
Exits with the exit code of check_submission.py (0 only if the zip passes).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import gen_hw2  # noqa: E402
import hw2_core as K  # noqa: E402

TOOL_DIRS = {"__pycache__", ".git", ".venv", "venv", "env", ".env", "site-packages", ".ipynb_checkpoints"}
OTHER_DIRS = {"specs", "spec_templates", "runs", "figs", "code", "submission"}
CODE_SUFFIXES = (".py", ".ipynb")


def code_files(kit: Path):
    out, left_out = [], []
    for f in sorted(kit.rglob("*")):
        if not f.is_file() or f.suffix.lower() not in CODE_SUFFIXES:
            continue
        rel = f.relative_to(kit)
        dirs = rel.parts[:-1]
        if any(part in TOOL_DIRS or part.startswith(".") for part in dirs):
            continue
        if any(part in OTHER_DIRS for part in dirs):
            left_out.append(rel.as_posix())
            continue
        out.append((f, "code/" + rel.as_posix()))
    return out, left_out


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ids", nargs="+", required=True, metavar="ID")
    ap.add_argument("--report", default="report.pdf")
    ap.add_argument("--results", default="results.json")
    ap.add_argument("--answers", default="answers.txt")
    ap.add_argument("--specs", default="specs")
    ap.add_argument("--out", default=".")
    a = ap.parse_args(argv)
    try:
        ids = gen_hw2.normalize_ids(a.ids)
    except ValueError as exc:
        ap.error(str(exc))
    missing = [p for p in (a.report, a.results, a.answers) if not Path(p).is_file()]
    if missing:
        print("Missing: " + ", ".join(str(Path(p).resolve()) for p in missing))
        if a.results in missing:
            print("Write results.json first: python HW2.py --ids " + " ".join(ids))
        if a.report in missing:
            print("Compile your report (report_template.tex) to report.pdf, or pass --report FILE")
        return 1
    sdir = Path(a.specs)
    specs = [sdir / f"{n}.json" for n in K.SPEC_NAMES if (sdir / f"{n}.json").is_file()]
    other = sorted(p.name for p in sdir.glob("*.json") if p.stem not in K.SPEC_NAMES) if sdir.is_dir() else []
    if other:
        print("Left out of specs/ (not a spec of Tbl. 1): " + ", ".join(other))
    results = Path(a.results)
    newer = [p.name for p in specs if p.stat().st_mtime > results.stat().st_mtime]
    if newer:
        print(f"WARNING: {', '.join(newer)} changed after {results} was written; rerun python HW2.py --ids "
              + " ".join(ids))
    code, left_out = code_files(HERE)
    if left_out:
        print("Left out of code/ (scripts in the folders " + ", ".join(f"{d}/" for d in sorted(OTHER_DIRS))
              + " are not submitted): " + ", ".join(left_out))
    files = [(Path(a.report), "report.pdf"), (results, "results.json"), (Path(a.answers), "answers.txt")]
    files += [(p, f"specs/{p.name}") for p in specs] + code
    zpath = Path(a.out) / ("HW2_" + "_".join(ids) + ".zip")
    zpath.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for src, arc in files:
            z.write(src, arc)
    print(f"Wrote {zpath} ({len(files)} files, {len(specs)} spec(s)); running: python check_submission.py {zpath}",
          flush=True)
    return subprocess.run([sys.executable, str(HERE / "check_submission.py"), str(zpath)]).returncode


if __name__ == "__main__":
    sys.exit(main())
