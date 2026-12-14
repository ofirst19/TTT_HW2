# =============================================================================
# DO NOT EDIT. This kit file is replaced by the original when your submission
# is graded (236767 HW2, kit version 1.1).
# =============================================================================
"""Your pair's assignment for HW2.

  python gen_hw2.py --ids ID1 [ID2] [--json]

Prints your corridor width w for exercise Ex1, your goal configuration q_g for exercise Ex3
(one of seven queries), and your seed offset: the seeds of every spec are the offset plus
0, 1, 2, ... (so every pair's runs differ).

The IDs are sorted internally, so their order does not matter; a student working alone passes
one ID. Pass each ID as its own argument (--ids 123456789 987654321), not joined by a comma and
not inside one pair of quotes. An ID has digits only, at most nine; one shorter than nine digits
gets its leading zeros back. Everything is deterministic.

Importable: normalize_ids(ids), assignment(ids).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from pathlib import Path

WIDTHS = (0.050, 0.055, 0.060, 0.065, 0.070, 0.075, 0.080)      # Ex1: corridor widths
# Ex3: the seven goal configurations (end effector inside the room); query 0 is the 2025-26 goal
QUERIES = (
    (0.30, 0.15, 1.00, 1.10),
    (0.15, 0.64, -0.10, 1.80),
    (0.33, 0.17, 0.47, 1.45),
    (0.27, 0.16, 0.90, 1.04),
    (0.66, -0.48, 0.77, 1.68),
    (0.21, 0.22, 0.73, 1.27),
    (0.71, -0.74, 1.27, 0.79),
)
OFFSET_STEP, OFFSET_SLOTS = 1000, 899          # seed offsets 1000, 2000, ..., 899000
ID_DIGITS = 9


def normalize_id(i) -> str:
    """One ID as nine digits; raises ValueError, saying what is wrong."""
    s = str(i).strip()
    if not s:
        raise ValueError("an ID is empty: pass one or two IDs, e.g. --ids 123456789 987654321")
    if re.search(r"[,;\s]", s):
        raise ValueError(f"{s!r} contains a comma, a semicolon, or a space: pass each ID as its own argument, "
                         "separated by a space (--ids 123456789 987654321)")
    if s[0] in "'\"" or s[-1] in "'\"":
        raise ValueError(f"the ID {s} is quoted: pass the digits alone (--ids 123456789 987654321)")
    if not re.fullmatch(r"[0-9]+", s):
        raise ValueError(f"the ID {s!r} is not all digits: pass your ID, at most {ID_DIGITS} digits 0-9")
    if len(s) > ID_DIGITS:
        raise ValueError(f"the ID {s} has {len(s)} digits; an ID has at most {ID_DIGITS} digits (if you joined two "
                         "IDs, pass them as two arguments: --ids 123456789 987654321)")
    return s.zfill(ID_DIGITS)


def normalize_ids(ids) -> list[str]:
    """The sorted, nine-digit IDs of a student or a pair; raises ValueError."""
    if isinstance(ids, (str, int)):
        ids = [ids]
    ids = list(ids)
    if not 1 <= len(ids) <= 2:
        raise ValueError(f"pass one or two IDs, not {len(ids)}")
    out = sorted(normalize_id(i) for i in ids)
    if len(out) == 2 and out[0] == out[1]:
        raise ValueError(f"the two IDs are the same ({out[0]}): a student working alone passes one ID")
    return out


def _rng(ids, purpose: str) -> random.Random:
    key = "|".join(normalize_ids(ids)) + "|HW2|" + purpose
    return random.Random(int(hashlib.sha256(key.encode()).hexdigest()[:16], 16))


def assignment(ids) -> dict:
    """{"ids", "w", "query", "q_g", "seed_offset"} of a pair."""
    ids = normalize_ids(ids)
    q = _rng(ids, "query").randrange(len(QUERIES))
    return {"ids": ids,
            "w": WIDTHS[_rng(ids, "width").randrange(len(WIDTHS))],
            "query": q,
            "q_g": list(QUERIES[q]),
            "seed_offset": OFFSET_STEP * (1 + _rng(ids, "seeds").randrange(OFFSET_SLOTS))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="HW2: your corridor width, goal configuration and seed offset (236767).")
    ap.add_argument("--ids", nargs="+", required=True, metavar="ID")
    ap.add_argument("--json", action="store_true", help="print JSON")
    a = ap.parse_args(argv)
    try:
        asg = assignment(a.ids)
    except ValueError as exc:
        ap.error(str(exc))
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        import hw2_core
        warning = hw2_core.kit_warning()
    except Exception as exc:                       # gen_hw2 must work even if the rest of the kit is broken
        warning = f"WARNING: the kit could not compare its files with MANIFEST.json ({type(exc).__name__}: {exc})"
    if warning:
        print(warning, file=sys.stderr if a.json else sys.stdout, flush=True)
    if a.json:
        print(json.dumps(asg))
        return 0
    print(f"HW2 assignment of {' '.join(asg['ids'])}:")
    print(f"  Ex1  corridor width     w = {asg['w']:.3f}")
    print(f"  Ex3  goal configuration q_g = ({', '.join(f'{v:.2f}' for v in asg['q_g'])})   (query {asg['query']})")
    print(f"  seed offset             {asg['seed_offset']}   (seeds {asg['seed_offset']}, {asg['seed_offset'] + 1}, ...)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
