# =============================================================================
# DO NOT EDIT. This kit file is replaced by the original when your submission
# is graded (236767 HW2, kit version 1.1).
# =============================================================================
"""The r-disk PRM of Lecture 4 (exercises Ex1 and Ex2), for the dot robot.

    roadmap = PRM(robot, n, rng)                 # n uniform samples of the free space
    out = roadmap.query(r, s, g, r_st)           # connect, then ask: are s and g connected?

PRM(robot, n, rng) draws n samples uniformly from the free space. query(r, s, g, r_st)
  (i)   connects every pair of samples within distance r whose segment is valid;
  (ii)  connects s, and g, to every sample within distance r_st whose segment is valid (and s to
        g directly if they are within r_st and their segment is valid);
  (iii) reports success, True iff s and g are in one connected component, and share, the
        fraction of the n samples that lie in the largest connected component of the roadmap
        of (i) alone (without s and g, which could otherwise join components).

One PRM object answers query() for several radii on the same samples, so a sweep over r (or
over gamma in r = gamma n^(-1/d)) uses one set of samples per seed: the results for each radius
are exactly those of a fresh PRM with that radius and those samples.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree


class PRM:
    def __init__(self, robot, n: int, rng, r_max: float | None = None):
        self.robot = robot
        self.n = int(n)
        self.X = robot.sample_free(rng, self.n)
        self.tree = cKDTree(self.X)
        self._pairs = None
        self._r_max = None
        if r_max is not None:
            self._candidates(r_max)

    def _candidates(self, r):
        """All valid sample-sample edges of length at most r (computed once for the largest r)."""
        if self._r_max is None or r > self._r_max:
            P = self.tree.query_pairs(r, output_type="ndarray")
            I, J = P[:, 0], P[:, 1]
            L = np.linalg.norm(self.X[I] - self.X[J], axis=1)
            ok = self.robot.segs_free(self.X[I], self.X[J])
            self._pairs = (I[ok], J[ok], L[ok])
            self._r_max = r
        return self._pairs

    def _endpoint(self, q, r):
        """The samples within r of q that q sees by a valid segment."""
        nb = np.array(self.tree.query_ball_point(q, r), dtype=int)
        if len(nb):
            nb = nb[self.robot.segs_free(np.repeat(np.asarray(q, float)[None], len(nb), 0), self.X[nb])]
        return nb

    def query(self, r: float, s, g, r_st: float):
        I, J, L = self._candidates(r)
        keep = L <= r
        n = self.n
        A = coo_matrix((np.ones(int(keep.sum())), (I[keep], J[keep])), shape=(n, n))
        _, lab = connected_components(A, directed=False)
        share = float(np.bincount(lab).max() / n)
        # s and g join the roadmap through their neighbours within r_st: they are connected iff some
        # component holds a neighbour of each (or s sees g directly within r_st)
        cs = set(lab[self._endpoint(s, r_st)].tolist())
        cg = set(lab[self._endpoint(g, r_st)].tolist())
        direct = (math.dist(s, g) <= r_st
                  and bool(self.robot.segs_free(np.asarray(s, float)[None], np.asarray(g, float)[None])[0]))
        return {"success": bool(direct or (cs & cg)), "share": share}
