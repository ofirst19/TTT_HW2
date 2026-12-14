# =============================================================================
# DO NOT EDIT. This kit file is replaced by the original when your submission
# is graded (236767 HW2, kit version 1.1).
# =============================================================================
"""Geometry shared by the robots: axis-aligned boxes, segment-box tests, shortest paths.

A box in d dimensions is a list [lo_1, hi_1, lo_2, hi_2, ..., lo_d, hi_d]; in the plane,
[x0, x1, y0, y1]. Boxes are OPEN sets: a point on a box's boundary is free, so paths may
touch obstacles and slide along their edges (as in HW1).
"""
from __future__ import annotations

import heapq
import math

import numpy as np

EPS = 1e-12            # a segment meets a box's interior only along a stretch longer than this (in t)


def box_dim(box) -> int:
    if len(box) % 2:
        raise ValueError(f"a box has two numbers per dimension, got {list(box)}")
    return len(box) // 2


def in_boxes(X, boxes):
    """Boolean array: True where the point X[i] lies in the interior of some box."""
    X = np.atleast_2d(np.asarray(X, float))
    bad = np.zeros(len(X), bool)
    for b in boxes:
        inside = np.ones(len(X), bool)
        for k in range(box_dim(b)):
            inside &= (X[:, k] > b[2 * k]) & (X[:, k] < b[2 * k + 1])
        bad |= inside
    return bad


def seg_hits_boxes(P, Q, boxes):
    """Boolean array: True where the segment P[i] -> Q[i] meets the interior of some box.

    Slab test (Liang-Barsky): along each axis the segment is inside the open slab of the
    box for t in an interval; the segment meets the box's interior iff the intersection of
    these intervals with [0, 1] is longer than EPS. A segment that lies on a box's face is
    outside the open slab, so it is free.
    """
    P = np.atleast_2d(np.asarray(P, float))
    Q = np.atleast_2d(np.asarray(Q, float))
    hit = np.zeros(len(P), bool)
    D = Q - P
    for b in boxes:
        t0 = np.zeros(len(P))
        t1 = np.ones(len(P))
        ok = np.ones(len(P), bool)
        for k in range(box_dim(b)):
            lo, hi = b[2 * k], b[2 * k + 1]
            d = D[:, k]
            p = P[:, k]
            par = np.abs(d) < 1e-15                          # parallel to this axis' slab
            ok &= ~(par & ((p <= lo) | (p >= hi)))           # ... and outside the open slab
            with np.errstate(divide="ignore", invalid="ignore"):
                a = (lo - p) / d
                c = (hi - p) / d
            t0 = np.maximum(t0, np.where(par, -np.inf, np.minimum(a, c)))
            t1 = np.minimum(t1, np.where(par, np.inf, np.maximum(a, c)))
        hit |= ok & (t1 - t0 > EPS)
    return hit


def shortest_path_2d(boxes, s, g):
    """Shortest path for a point among open boxes in [0, 1]^2: Dijkstra on the visibility graph
    of s, g and the boxes' corners (a shortest path bends only at corners). Returns (cost, path);
    cost is math.inf if g cannot be reached."""
    pts = [tuple(map(float, s)), tuple(map(float, g))]
    for x0, x1, y0, y1 in boxes:
        for c in ((x0, y0), (x0, y1), (x1, y0), (x1, y1)):
            if 0 <= c[0] <= 1 and 0 <= c[1] <= 1 and not in_boxes([c], boxes)[0]:
                pts.append((float(c[0]), float(c[1])))
    P = np.array(pts)
    m = len(P)
    I, J = np.triu_indices(m, 1)
    free = ~seg_hits_boxes(P[I], P[J], boxes)
    adj = [[] for _ in range(m)]
    for a, b, f in zip(I, J, free):
        if f:
            w = math.dist(P[a], P[b])
            adj[a].append((b, w))
            adj[b].append((a, w))
    dist = [math.inf] * m
    prev = [-1] * m
    dist[0] = 0.0
    pq = [(0.0, 0)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, w in adj[u]:
            if d + w < dist[v]:
                dist[v] = d + w
                prev[v] = u
                heapq.heappush(pq, (dist[v], v))
    if math.isinf(dist[1]):
        return math.inf, None
    path, u = [], 1
    while u >= 0:
        path.append(tuple(P[u]))
        u = prev[u]
    return dist[1], path[::-1]
