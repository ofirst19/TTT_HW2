# =============================================================================
# DO NOT EDIT. This kit file is replaced by the original when your submission
# is graded (236767 HW2, kit version 1.1).
# =============================================================================
"""The planar 4-DOF arm of exercise Ex3.

Links of lengths 80, 70, 40 and 40, base at (0, 0); joint i turns link i relative to link i - 1,
and each joint angle lies in [-pi, pi]. The distance between configurations is Euclidean in
R^4 (no wrap-around). The workspace is [0, 300]^2 with open boxes [x0, x1, y0, y1] as obstacles.

A configuration is valid iff (i) every joint (the base and the four link ends) lies in the
workspace, (ii) no two non-adjacent links intersect (touching counts as intersecting), and
(iii) no link meets the interior of an obstacle box. The links are checked as segments at the
configuration itself, so a link lying wholly inside a wall is caught.

An edge q0 -> q1 is checked at the configurations q0 + (i / k)(q1 - q0), i = 1, ..., k, with
k = ceil(|q1 - q0| / 0.05) (at most 0.05 rad apart), in order from q0, and the check stops at
the first invalid one.

Counter: `checks` counts CONFIGURATION checks: each checked configuration counts one. An edge
check counts the configurations it checks, up to and including the first invalid one; the
extend step of the RRT also counts one for x_rand (E1) or x_new (E2).
"""
from __future__ import annotations

import math

import numpy as np

from .geometry import seg_hits_boxes

LINKS = np.array([80.0, 70.0, 40.0, 40.0])
LINKS_T = tuple(float(v) for v in LINKS)
WORKSPACE = 300.0
RES = 0.05                                # edge resolution (rad)
NON_ADJACENT = ((0, 2), (0, 3), (1, 3))   # link pairs that must not intersect


def room(gap=(130, 170)):
    """The room of Ex3: walls 20 thick, outer box 80 <= x, y <= 220, a gap a <= x <= b in its
    bottom wall."""
    a, b = gap
    return [[80, 100, 80, 220], [200, 220, 80, 220], [80, 220, 200, 220], [80, a, 80, 100], [b, 220, 80, 100]]


def _seg_x(a, b, c, d):
    """Segments ab and cd intersect (touching counts), broadcast over leading axes."""
    def orient(p, q, r):
        return (q[..., 0] - p[..., 0]) * (r[..., 1] - p[..., 1]) - (q[..., 1] - p[..., 1]) * (r[..., 0] - p[..., 0])
    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    return (o1 * o2 <= 0) & (o3 * o4 <= 0) & ~((o1 == 0) & (o2 == 0))


def _seg_x1(a, b, c, d):
    """Scalar version of _seg_x."""
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    o1, o2, o3, o4 = o(a, b, c), o(a, b, d), o(c, d, a), o(c, d, b)
    return o1 * o2 <= 0 and o3 * o4 <= 0 and not (o1 == 0 and o2 == 0)


class Arm:
    name = "arm4"
    dim = 4

    def __init__(self, boxes=None):
        self.boxes = room() if boxes is None else [list(map(float, b)) for b in boxes]
        for b in self.boxes:
            if len(b) != 4:
                raise ValueError(f"the arm's obstacles are boxes [x0, x1, y0, y1], got {b}")
        self.checks = 0

    @staticmethod
    def fk(Q):
        """Joint positions, shape (N, 5, 2): the base and the end of each link."""
        Q = np.atleast_2d(np.asarray(Q, float))
        ang = np.cumsum(Q, axis=1)
        steps = LINKS[:, None] * np.stack([np.cos(ang), np.sin(ang)], axis=-1)
        return np.concatenate([np.zeros((len(Q), 1, 2)), np.cumsum(steps, axis=1)], axis=1)

    # -------------------------------------------------------------- validity
    def valid_batch(self, Q, count=True):
        """Validity of each configuration Q[i] (counts len(Q) checks if count)."""
        Q = np.atleast_2d(np.asarray(Q, float))
        if count:
            self.checks += len(Q)
        J = self.fk(Q)
        ok = np.all((J >= 0) & (J <= WORKSPACE), axis=(1, 2))
        A, B = J[:, :-1], J[:, 1:]
        for i, j in NON_ADJACENT:
            ok &= ~_seg_x(A[:, i], B[:, i], A[:, j], B[:, j])
        if self.boxes:
            ok &= ~seg_hits_boxes(A.reshape(-1, 2), B.reshape(-1, 2), self.boxes).reshape(-1, 4).any(axis=1)
        return ok

    def valid_one(self, q) -> bool:
        """The same predicate as valid_batch for one configuration, in plain Python (not counted)."""
        x = y = a = 0.0
        P = [(0.0, 0.0)]
        for L, t in zip(LINKS_T, q):
            a += t
            x += L * math.cos(a)
            y += L * math.sin(a)
            if x < 0 or x > WORKSPACE or y < 0 or y > WORKSPACE:
                return False
            P.append((x, y))
        for (x0, x1, y0, y1) in self.boxes:
            for i in range(4):
                px, py = P[i]
                dx = P[i + 1][0] - px
                dy = P[i + 1][1] - py
                t0, t1 = 0.0, 1.0
                hit = True
                for p, d, lo, hi in ((px, dx, x0, x1), (py, dy, y0, y1)):
                    if abs(d) < 1e-15:
                        if p <= lo or p >= hi:
                            hit = False
                            break
                    else:
                        u, v = (lo - p) / d, (hi - p) / d
                        if u > v:
                            u, v = v, u
                        t0 = max(t0, u)
                        t1 = min(t1, v)
                if hit and t1 - t0 > 1e-12:
                    return False
        for i, j in NON_ADJACENT:
            if _seg_x1(P[i], P[i + 1], P[j], P[j + 1]):
                return False
        return True

    def valid(self, q) -> bool:
        q = np.asarray(q, float)
        return bool(np.all(np.abs(q) <= math.pi) and self.valid_one(q))

    def edge_free(self, q0, q1) -> bool:
        """Check the edge q0 -> q1 at resolution RES, in order from q0; counts the configurations
        checked, up to and including the first invalid one."""
        q0 = np.asarray(q0, float)
        q1 = np.asarray(q1, float)
        n = max(int(np.ceil(np.linalg.norm(q1 - q0) / RES)), 1)
        if n <= 16:                                   # short edges: one configuration at a time
            dq = (q1 - q0) / n
            for i in range(1, n + 1):
                self.checks += 1
                if not self.valid_one(q0 + i * dq):
                    return False
            return True
        # long edges: all configurations at once (faster), counted as if checked in order
        Q = q0 + (np.arange(1, n + 1) / n)[:, None] * (q1 - q0)
        ok = self.valid_batch(Q, count=False)
        if ok.all():
            self.checks += n
            return True
        self.checks += int(np.argmin(ok)) + 1
        return False

    # -------------------------------------------------------------- sampling (RRT)
    def uniform_block(self, rng, m: int):
        """m uniform samples of [-pi, pi]^4 and their validity (not counted here: the extend step
        counts the check of x_rand)."""
        Q = rng.uniform(-np.pi, np.pi, (m, 4))
        return Q, self.valid_batch(Q, count=False)

    # -------------------------------------------------------------- counted checks (RRTs)
    def check_new(self, x_near, x_new, known_valid=None) -> bool:
        """The extend step's test: one check for x_new itself (its validity is known_valid when
        x_new is the sample x_rand), then the edge x_near -> x_new."""
        self.checks += 1
        ok = bool(known_valid) if known_valid is not None else self.valid_one(x_new)
        return ok and self.edge_free(x_near, x_new)

    def edges_free(self, Ps, q):
        return np.array([self.edge_free(p, q) for p in np.atleast_2d(Ps)], bool)
