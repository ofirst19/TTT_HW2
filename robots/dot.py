# =============================================================================
# DO NOT EDIT. This kit file is replaced by the original when your submission
# is graded (236767 HW2, kit version 1.1).
# =============================================================================
"""The dot robot: a point in the unit square [0, 1]^2 or the unit cube [0, 1]^3 among open boxes.

Configurations are points; the distance is Euclidean. A configuration is valid iff it lies in
[0, 1]^d and in no box's interior; a straight edge is valid iff it meets no box's interior (the
test is exact, see geometry.seg_hits_boxes), so no resolution is involved.

Counter: `checks` counts EDGE checks made by the RRTs (one per tested edge). The PRM checks its
edges with `segs_free`, which does not count.
"""
from __future__ import annotations

import numpy as np

from .geometry import box_dim, in_boxes, seg_hits_boxes


class Dot:
    name = "dot"

    def __init__(self, d: int, boxes=()):
        if d not in (2, 3):
            raise ValueError(f"the dot robot lives in d = 2 or d = 3, not d = {d}")
        self.dim = d
        self.boxes = [list(map(float, b)) for b in boxes]
        for b in self.boxes:
            if box_dim(b) != d:
                raise ValueError(f"box {b} has {box_dim(b)} dimensions; the dot robot has {d}")
        self.checks = 0

    # -------------------------------------------------------------- validity
    def valid(self, q) -> bool:
        q = np.asarray(q, float)
        return bool(np.all((q >= 0) & (q <= 1)) and not in_boxes(q[None], self.boxes)[0])

    def segs_free(self, P, Q):
        """Boolean array, True where the segment P[i] -> Q[i] is valid (not counted)."""
        if not self.boxes:
            return np.ones(len(np.atleast_2d(P)), bool)
        return ~seg_hits_boxes(P, Q, self.boxes)

    # -------------------------------------------------------------- sampling
    def sample_free(self, rng, n: int):
        """n uniform samples of the free space (rejection sampling in batches of 2n)."""
        out, got = [], 0
        while got < n:
            X = rng.random((2 * n, self.dim))
            if self.boxes:
                X = X[~in_boxes(X, self.boxes)]
            out.append(X)
            got += len(X)
        return np.vstack(out)[:n]

    def uniform_block(self, rng, m: int):
        """m uniform samples of [0, 1]^d (valid or not) and their validity (not counted)."""
        X = rng.random((m, self.dim))
        return X, ~in_boxes(X, self.boxes) if self.boxes else np.ones(m, bool)

    # -------------------------------------------------------------- counted checks (RRTs)
    def check_new(self, x_near, x_new, known_valid=None) -> bool:
        """The extend step's test: is the edge x_near -> x_new valid? One edge check."""
        self.checks += 1
        return bool(self.segs_free(np.asarray(x_near)[None], np.asarray(x_new)[None])[0])

    def edges_free(self, Ps, q):
        """Validity of the edges Ps[i] -> q, one edge check each."""
        Ps = np.atleast_2d(Ps)
        self.checks += len(Ps)
        return self.segs_free(Ps, np.repeat(np.asarray(q, float)[None], len(Ps), 0))
