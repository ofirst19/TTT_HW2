# =============================================================================
# DO NOT EDIT. This kit file is replaced by the original when your submission
# is graded (236767 HW2, kit version 1.1). To change how a figure looks, copy
# this file under another name and edit the copy.
# =============================================================================
"""The figures of each exercise and the numbers the exercises ask for, from results.json.

  python plots.py                         (results.json -> figs/Ex1.pdf, Ex2_d2.pdf, Ex2_d3.pdf, Ex3.pdf, Ex4.pdf)
  python plots.py --results runs/Ex1.json (the file that run_exercise.py wrote for one spec)
  python plots.py --only Ex3 --figs myfigs --png

The numbers are printed and also written to figs/numbers.json. The grader computes the same
numbers from its own rerun, with this file.
  Ex1  the empirical success rate per n; n-hat_90, where it first crosses 0.9 (interpolated
       linearly in log n); n90 (the largest n of the spec: n90 only in the spec of step 3) and
       n90 / n-hat_90; step 6: the
       success rate at N and whether it is below 0.5.
  Ex2  per n: the gamma where the success rate first crosses 0.1, 0.5 and 0.9 (interpolated
       linearly), and the width of the rise (0.9 crossing minus 0.1 crossing); gamma-hat, the 0.5
       crossing at the largest n; the expected number of neighbours mu(B_1) gamma-hat^d; the share
       of the samples in the largest component, per gamma (the second plot).
  Ex3  per variant: the empirical success rate, the median and the interquartile range of the
       configuration checks to the first solution (an unsolved run counts as the cap); per extend
       rule: the ratio of the medians (p_bias 0.2 over 0.05) and the fraction of the seeds on
       which p_bias = 0.2 needs more checks; step 5: whether the median at 0.2 is lower.
  Ex4  c* (shortest path to the goal disc, by the visibility graph); per planner and checkpoint:
       the median and the interquartile range of cost / c* (no solution: infinite), the median
       number of edge checks; step 5: the median at the last checkpoint against that of RRT* in
       Ex4.json, and whether it is at least 5% above.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

import hw2_core as K  # noqa: E402


# ------------------------------------------------------------------ helpers
def quantile(x, q):
    """The q-quantile of x (linear interpolation, as numpy's default), with inf allowed."""
    x = np.sort(np.asarray(x, float))
    if not len(x):
        return math.nan
    h = (len(x) - 1) * q
    lo, hi = int(math.floor(h)), int(math.ceil(h))
    if lo == hi or x[lo] == x[hi]:
        return float(x[lo])
    if math.isinf(x[hi]):
        return math.inf
    return float(x[lo] + (h - lo) * (x[hi] - x[lo]))


def cross(xs, ps, level, log=False):
    """The x at which ps first crosses `level` from below (p0 < level <= p1), interpolated
    linearly (in log x if log). None if it never does."""
    for (x0, p0), (x1, p1) in zip(zip(xs, ps), zip(xs[1:], ps[1:])):
        if p0 < level <= p1:
            t = (level - p0) / (p1 - p0)
            if log:
                return math.exp(math.log(x0) + t * (math.log(x1) - math.log(x0)))
            return x0 + t * (x1 - x0)
    return None


def ball_volume(d):
    return math.pi ** (d / 2) / math.gamma(d / 2 + 1)


def fmt(v, nd=3):
    if v is None:
        return "none"
    if isinstance(v, float) and math.isinf(v):
        return "inf"
    return f"{v:,.{nd}f}"


def _prm_rates(var):
    """{n: (success rates per radius, mean shares per radius)} of a PRM variant."""
    out = {}
    for n in var["planner"]["n"]:
        runs = [r for r in var["runs"] if r["n"] == n]
        S = np.array([r["success"] for r in runs], float)
        H = np.array([r["share"] for r in runs], float)
        out[n] = (S.mean(axis=0).tolist(), H.mean(axis=0).tolist(), len(runs))
    return out


# ------------------------------------------------------------------ Ex1
def ex1(entry, boundary=None):
    var = entry["variants"][0]
    ns = var["planner"]["n"]
    rates = [_prm_rates(var)[n][0][0] for n in ns]
    nh = cross(ns, rates, 0.9, log=True)
    n90 = max(ns)
    out = {"n": ns, "success_rate": rates, "n90": n90, "n_hat_90": nh,
           "ratio": (n90 / nh) if nh else None, "r": var["planner"]["r"][0]}
    lines = ["Ex1 (step 3): r = %s" % fmt(out["r"], 5),
             "   n:            " + " ".join(f"{n:>7,}" for n in ns),
             "   success rate: " + " ".join(f"{p:>7.3f}" for p in rates),
             f"   n90 = {n90:,} (the largest n of the spec; it is n90 only on the map of step 1)",
             f"   n-hat_90 = {fmt(nh, 0)}"
             + (f";  (largest n) / n-hat_90 = {n90 / nh:.2f}" if nh else
                "  (the success rate does not cross 0.9 inside the grid)")]
    return out, lines


def ex1_boundary(entry):
    var = entry["variants"][0]
    N = var["planner"]["n"][0]
    p = _prm_rates(var)[N][0][0]
    out = {"N": N, "r": var["planner"]["r"][0], "success_rate": p, "predicate": p < 0.5}
    return out, [f"Ex1 (step 6): r = {out['r']:.5f}, n = N = {N:,}: success rate {p:.3f} "
                 f"(below 0.5: {'yes' if p < 0.5 else 'no'})"]


def fig_ex1(entry, boundary, path):
    import matplotlib.pyplot as plt
    out, _ = ex1(entry)
    fig, ax = plt.subplots(figsize=(4.6, 2.9))
    ax.plot(out["n"], out["success_rate"], "o-", color="C0", label=f"$r = {out['r']:.4f}$ (step 3)")
    ax.axvline(out["n90"], color="k", lw=0.8, ls=":")
    ax.text(out["n90"] * 0.95, 0.45, r"$n_{90}$", ha="right")
    if out["n_hat_90"]:
        ax.axvline(out["n_hat_90"], color="C0", lw=0.8, ls=":")
        ax.text(out["n_hat_90"] * 1.05, 0.08, r"$\hat n_{90}$", color="C0")
    if boundary is not None:
        b, _ = ex1_boundary(boundary)
        ax.plot([b["N"]], [b["success_rate"]], "^", color="C3", ms=7, label=f"$r = {b['r']:.4f}$ (step 6)")
    ax.axhline(0.9, color="gray", lw=0.6)
    ax.set_xscale("log")
    # label 1, 2 and 5 times the powers of ten only: on a grid narrower than a decade, the default
    # labels of the minor ticks (3x10^3, 4x10^3, ...) overlap
    from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter
    ax.xaxis.set_major_locator(LogLocator(base=10, subs=(1.0, 2.0, 5.0)))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:,.0f}"))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel("$n$ (samples)")
    ax.set_ylabel("empirical success rate")
    ax.set_ylim(-0.03, 1.03)
    ax.legend(loc="upper left", fontsize=7, frameon=False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# ------------------------------------------------------------------ Ex2
def ex2(entry):
    var = entry["variants"][0]
    d = int(entry["spec"]["robot"][-1])
    gs = var["planner"]["gamma"]
    R = _prm_rates(var)
    per_n = {}
    for n, (ps, sh, k) in R.items():
        c = {lv: cross(gs, ps, lv) for lv in (0.1, 0.5, 0.9)}
        per_n[n] = {"success_rate": ps, "share": sh, "cross_10": c[0.1], "cross_50": c[0.5], "cross_90": c[0.9],
                    "width": (c[0.9] - c[0.1]) if c[0.1] is not None and c[0.9] is not None else None}
    nmax = max(R)
    gh = per_n[nmax]["cross_50"]
    out = {"d": d, "gamma": gs, "per_n": {str(n): v for n, v in per_n.items()}, "gamma_hat": gh,
           "neighbours": ball_volume(d) * gh ** d if gh is not None else None}
    lines = [f"Ex2 (d = {d}):"]
    for n, v in per_n.items():
        lines.append(f"   n = {n:>6,}: success crosses 0.1 / 0.5 / 0.9 at gamma = {fmt(v['cross_10'])} / "
                     f"{fmt(v['cross_50'])} / {fmt(v['cross_90'])}; width {fmt(v['width'])}")
    lines.append(f"   gamma-hat = {fmt(gh)} (0.5 crossing at n = {nmax:,}); expected neighbours "
                 f"mu(B_1) gamma-hat^{d} = {fmt(out['neighbours'], 2)}")
    return out, lines


def fig_ex2(entry, path):
    import matplotlib.pyplot as plt
    out, _ = ex2(entry)
    gs = out["gamma"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.4, 2.6))
    for (n, v), col in zip(out["per_n"].items(), ("C0", "C1", "C2", "C3", "C4")):
        lab = f"$n = {int(n):,}$".replace(",", "{,}")
        a.plot(gs, v["success_rate"], "o-", ms=1.8, lw=0.9, color=col, label=lab)
        b.plot(gs, v["share"], "o-", ms=1.8, lw=0.9, color=col, label=lab)
    if out["gamma_hat"] is not None:
        for ax in (a, b):
            ax.axvline(out["gamma_hat"], color="k", lw=0.7, ls=":")
        a.text(out["gamma_hat"] + 0.02, 0.06, rf"$\hat\gamma = {out['gamma_hat']:.3f}$", fontsize=7)
    a.axhline(0.5, color="gray", lw=0.5)
    a.set_ylabel("empirical success rate", fontsize=8)
    b.set_ylabel("share of samples in\nthe largest component", fontsize=8)
    for ax in (a, b):
        ax.set_xlabel(r"$\gamma$ in $r_n = \gamma\, n^{-1/d}$" + f"  ($d = {out['d']}$)", fontsize=8)
        ax.set_ylim(-0.03, 1.03)
        ax.tick_params(labelsize=7)
    a.legend(fontsize=6.5, frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# ------------------------------------------------------------------ Ex3
def _checks(var):
    cap = var["planner"]["max_checks"]
    return {r["seed"]: (r["checks"] if r["ok"] else cap) for r in var["runs"]}, \
        float(np.mean([r["ok"] for r in var["runs"]]))


def ex3(entry, step=2):
    rows = {}
    for var in entry["variants"]:
        c, ok = _checks(var)
        x = np.array(list(c.values()), float)
        rows[(var["planner"]["extend"], var["planner"]["p_bias"])] = {
            "success_rate": ok, "median": quantile(x, 0.5), "q25": quantile(x, 0.25), "q75": quantile(x, 0.75),
            "checks": c}
    out = {"variants": {f"{e} p_bias={p:g}": {k: v for k, v in r.items() if k != "checks"}
                        for (e, p), r in rows.items()}, "rules": {}}
    lines = [f"Ex3 (step {step}): configuration checks to the first solution (unsolved = the cap)"]
    for (e, p), r in rows.items():
        lines.append(f"   {e}, p_bias = {p:<4g}: success rate {r['success_rate']:.2f}; median {r['median']:,.0f}; "
                     f"IQR {r['q25']:,.0f} to {r['q75']:,.0f}")
    for e in sorted({e for e, _ in rows}):
        a, b = rows.get((e, 0.05)), rows.get((e, 0.2))
        if a and b:
            seeds = sorted(set(a["checks"]) & set(b["checks"]))
            more = float(np.mean([b["checks"][s] > a["checks"][s] for s in seeds]))
            ratio = b["median"] / a["median"]
            out["rules"][e] = {"ratio": ratio, "more_at_0.2": more, "predicate": b["median"] < a["median"]}
            lines.append(f"   {e}: median at 0.2 / median at 0.05 = {ratio:.2f}; 0.2 needs more checks on "
                         f"{100 * more:.0f}% of the seeds" + (f"; median at 0.2 lower: "
                                                              f"{'yes' if b['median'] < a['median'] else 'no'}"
                                                              if step == 5 else ""))
    return out, lines


def fig_ex3(entry, boundary, path):
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(4.8, 2.7))
    data, labels = [], []
    for ent, tag in ((entry, "room"), (boundary, "your map")):
        if ent is None:
            continue
        for var in ent["variants"]:
            c, _ = _checks(var)
            data.append(np.array(list(c.values()), float))
            labels.append(f"{var['planner']['extend']}, {100 * var['planner']['p_bias']:g}%\n{tag}")
    pos = list(range(1, len(data) + 1))
    ax.boxplot(data, positions=pos, widths=0.6, whis=(5, 95), showfliers=False, medianprops=dict(color="C3"))
    jitter = np.random.default_rng(1)
    for x, dd in zip(pos, data):
        ax.plot(np.full(len(dd), x) + jitter.uniform(-0.18, 0.18, len(dd)), dd, ".", ms=2, color="0.4")
    ax.set_xticks(pos)
    ax.set_xticklabels(labels, fontsize=6.5)
    ax.set_yscale("log")
    ax.set_ylabel("configuration checks\nto the first solution", fontsize=8)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# ------------------------------------------------------------------ Ex4
def cstar(spec):
    from robots.geometry import shortest_path_2d
    c, _ = shortest_path_2d(K.boxes_of(spec), spec["start"], spec["goal"])
    return c - spec.get("goal_radius", 0.0)


def _ex4_stats(var, cs):
    cps = var["planner"]["checkpoints"]
    C = np.array([[math.inf if c is None else c / cs for c in r["cost"]] for r in var["runs"]], float)
    Kc = np.array([r["checks"] for r in var["runs"]], float)
    return {"checkpoints": cps,
            "median": [quantile(C[:, i], 0.5) for i in range(len(cps))],
            "q25": [quantile(C[:, i], 0.25) for i in range(len(cps))],
            "q75": [quantile(C[:, i], 0.75) for i in range(len(cps))],
            "median_checks": [quantile(Kc[:, i], 0.5) for i in range(len(cps))],
            "solved_at_end": float(np.mean(np.isfinite(C[:, -1])))}


def ex4(entry):
    cs = cstar(entry["spec"])
    out = {"c_star": cs, "planners": {}}
    lines = [f"Ex4 (step 2): c* = {cs:.4f}; median cost / c* [IQR] and median edge checks"]
    for var in entry["variants"]:
        st = _ex4_stats(var, cs)
        out["planners"][var["label"]] = st
        lines.append(f"   {var['label']}:")
        for i, cp in enumerate(st["checkpoints"]):
            lines.append(f"      {cp:>6,} iterations: {fmt(st['median'][i])} [{fmt(st['q25'][i])}, {fmt(st['q75'][i])}]"
                         f"; {st['median_checks'][i]:,.0f} edge checks")
    return out, lines


def ex4_boundary(entry, main=None):
    cs = cstar(entry["spec"])
    var = entry["variants"][0]
    st = _ex4_stats(var, cs)
    out = {"c_star": cs, "k": var["planner"]["k"], "stats": st, "median_end": st["median"][-1]}
    lines = [f"Ex4 (step 5): RRT* with k = {var['planner']['k']}: median cost / c* at "
             f"{st['checkpoints'][-1]:,} iterations = {fmt(st['median'][-1])}"]
    if main is not None:
        ref = [v for v in main["variants"] if v["planner"]["name"] == "rrtstar"]
        if ref:
            m = _ex4_stats(ref[0], cs)["median"][-1]
            out["rrtstar_median_end"] = m
            out["percent_above"] = 100 * (st["median"][-1] / m - 1)
            out["predicate"] = st["median"][-1] >= 1.05 * m
            lines.append(f"   RRT* of Ex4.json: {fmt(m)}; k = {var['planner']['k']} is {out['percent_above']:.1f}% above "
                         f"(at least 5%: {'yes' if out['predicate'] else 'no'})")
    else:
        lines.append("   (run specs/Ex4.json too, to compare with RRT*)")
    return out, lines


def fig_ex4(entry, boundary, path):
    import matplotlib.pyplot as plt
    out, _ = ex4(entry)
    series = list(out["planners"].items())
    if boundary is not None:
        b, _ = ex4_boundary(boundary)
        series.append((f"RRT*, $k = {b['k']}$ (step 5)", b["stats"]))
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(6.4, 2.6))
    for (lab, st), col in zip(series, ("C3", "C0", "C2", "C4")):
        cps = st["checkpoints"]
        ax.plot(cps, st["median"], "o-", color=col, ms=3, label=lab.replace(" E2 p_bias=0.05", ""))
        ax.fill_between(cps, st["q25"], st["q75"], color=col, alpha=0.18, lw=0)
        bx.plot(cps, st["median_checks"], "o-", color=col, ms=3)
    ax.axhline(1, color="k", lw=0.6, ls="--")
    ax.set_xscale("log")
    ax.set_xlabel("iterations")
    ax.set_ylabel("cost / $c^*$ (median, IQR)", fontsize=8)
    ax.legend(fontsize=6.5, frameon=False)
    bx.set_xscale("log")
    bx.set_yscale("log")
    bx.set_xlabel("iterations")
    bx.set_ylabel("edge checks (median)", fontsize=8)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# ------------------------------------------------------------------ driver
def summarize(name, entry, others=None):
    """(numbers, printed lines) of the spec `name` (one of K.SPEC_NAMES, or an exploration spec
    whose "exercise" and "part" say which analysis applies)."""
    others = others or {}
    spec = entry["spec"]
    ex, part = spec.get("exercise", name.split("_")[0]), spec.get("part", "main")
    if ex == "Ex1":
        return ex1_boundary(entry) if part == "boundary" else ex1(entry)
    if ex == "Ex2":
        return ex2(entry)
    if ex == "Ex3":
        return ex3(entry, 5 if part == "boundary" else 2)
    if ex == "Ex4":
        return ex4_boundary(entry, others.get("Ex4")) if part == "boundary" else ex4(entry)
    return {}, [f"{name}: no analysis for this spec"]


def load_entries(path):
    """{name: entry} from results.json, or from one runs/<name>.json of run_exercise.py."""
    data = K.load_results(path)
    if "specs" in data:
        return {n: e for n, e in data["specs"].items() if "variants" in e}
    return {data["name"]: data}


def draw_all(entries, figdir, ext="pdf"):
    figdir = Path(figdir)
    figdir.mkdir(parents=True, exist_ok=True)
    import matplotlib
    matplotlib.use("Agg")
    matplotlib.rcParams.update({"pdf.fonttype": 42, "font.size": 9})
    made = []
    e = entries.get
    if e("Ex1"):
        fig_ex1(e("Ex1"), e("Ex1_boundary"), figdir / f"Ex1.{ext}")
        made.append(f"Ex1.{ext}")
    for nm, tag in (("Ex2", "d2"), ("Ex2_boundary", "d3")):
        if e(nm):
            fig_ex2(e(nm), figdir / f"Ex2_{tag}.{ext}")
            made.append(f"Ex2_{tag}.{ext}")
    if e("Ex3") or e("Ex3_boundary"):
        fig_ex3(e("Ex3"), e("Ex3_boundary"), figdir / f"Ex3.{ext}")
        made.append(f"Ex3.{ext}")
    if e("Ex4"):
        fig_ex4(e("Ex4"), e("Ex4_boundary"), figdir / f"Ex4.{ext}")
        made.append(f"Ex4.{ext}")
    return made


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", default="results.json")
    ap.add_argument("--figs", default="figs", help="folder for the figures (default: figs)")
    ap.add_argument("--only", nargs="+", metavar="NAME", help="only these specs (e.g. Ex1 Ex1_boundary)")
    ap.add_argument("--png", action="store_true", help="PNG figures instead of PDF")
    ap.add_argument("--no-figs", action="store_true")
    a = ap.parse_args(argv)
    w = K.kit_warning()
    if w:
        print(w)
    if not Path(a.results).is_file():
        print(f"{a.results} not found: run python HW2.py --ids ID1 ID2 first (or pass --results runs/<name>.json)")
        return 1
    entries = load_entries(a.results)
    if a.only:
        entries = {n: v for n, v in entries.items() if n in a.only or n.split("_")[0] in a.only}
    numbers = {}
    order = [n for n in K.SPEC_NAMES if n in entries] + [n for n in entries if n not in K.SPEC_NAMES]
    for n in order:
        try:
            num, lines = summarize(n, entries[n], entries)
        except Exception as exc:
            num, lines = {"error": str(exc)}, [f"{n}: cannot summarize ({type(exc).__name__}: {exc})"]
        numbers[n] = num
        print("\n".join(lines))
    if not a.no_figs:
        made = draw_all(entries, a.figs, "png" if a.png else "pdf")
        if made:
            print(f"Figures in {a.figs}/: " + ", ".join(made))
        Path(a.figs, "numbers.json").write_text(json.dumps(numbers, indent=1, default=str) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
