# =============================================================================
# DO NOT EDIT. This kit file is replaced by the original when your submission
# is graded (236767 HW2, kit version 1.1).
# =============================================================================
"""RRT* of Lecture 5 (exercise Ex4), on top of the RRT of planners/rrt.py.

Each iteration first does what RRT does (sample x_rand with goal biasing, find x_nearest, steer
to x_new by E1 or E2, check the edge x_nearest -> x_new). If x_new is added, RRT* then
  (i)   takes X_near, the tree vertices within distance min{r(|V|), eta} of x_new, where |V| is the
        number of tree vertices (x_new included) and
            r(i) = gamma' (log i / i)^(1/(d+1))           (Solovey et al. 2020, Alg. 2),
        or, with k given, the k tree vertices nearest to x_new instead;
  (ii)  gives x_new the cheapest parent among x_nearest and X_near whose edge to x_new is valid;
  (iii) rewires: every vertex x of X_near (and x_nearest) whose cost drops when its parent is
        x_new, through a valid edge, gets x_new as its parent, and the cost decrease is passed
        down to x's subtree.
Each edge check in (ii) counts one check (robot.edges_free); (iii) reuses the results of (ii).

With k = 1, X_near is {x_nearest} (x_nearest is also the tree vertex nearest to x_new), so there
is nothing to choose or rewire: RRT* with k = 1 is RRT, and with the same seeds it builds the
same tree.

The random streams are those of planners/rrt.py (seed s: rng = default_rng(s) for the uniform
samples, coin_rng = default_rng(10**6 + s) for the goal coin and the goal-disc points).

    run_rrtstar(robot, start, goal, extend, p_bias, eta, rng, coin_rng, goal_radius, iterations,
                checkpoints, gamma_prime=1.65, k=None) -> dict
"""
from __future__ import annotations

import math

import numpy as np

from .rrt import BLOCK, Sampler, in_goal, steer


def radius(i, gamma_prime, d):
    """r(i) = gamma' (log i / i)^(1/(d+1)), for i >= 2."""
    i = max(i, 2)
    return gamma_prime * (math.log(i) / i) ** (1 / (d + 1))


def run_rrtstar(robot, start, goal, extend, p_bias, eta, rng, coin_rng, goal_radius, iterations,
                checkpoints=(), gamma_prime=1.65, k=None):
    goal = np.asarray(goal, float)
    d = robot.dim
    sampler = Sampler(robot, goal, goal_radius, p_bias, rng, coin_rng)
    robot.checks = 0
    N = iterations + 1
    X = np.empty((N, d))
    X[0] = start
    parent = np.full(N, -1)
    cost = np.zeros(N)
    kids = [[] for _ in range(N)]
    is_goal_vertex = np.zeros(N, bool)
    n = 1
    cps = list(checkpoints)
    out_cost, out_checks = [], []
    for it in range(1, iterations + 1):
        x_rand, rand_ok, _ = sampler.next()
        D = X[:n] - x_rand
        d2 = np.einsum("ij,ij->i", D, D)
        j = int(np.argmin(d2))                         # x_nearest
        dj = math.sqrt(d2[j])
        if dj > 1e-12:
            x_new, is_rand = steer(X[j], x_rand, dj, extend, eta)
            if robot.check_new(X[j], x_new, rand_ok if is_rand else None):
                v = n
                n += 1
                X[v] = x_new
                Dv = X[:v] - x_new
                dv = np.sqrt(np.einsum("ij,ij->i", Dv, Dv))
                # (i) X_near
                if k is None:
                    near = np.flatnonzero(dv <= min(radius(v + 1, gamma_prime, d), eta))
                else:
                    near = np.argpartition(dv, min(k, v) - 1)[:min(k, v)] if v > k else np.arange(v)
                near = near[near != j]
                # (ii) the cheapest parent among x_nearest and X_near
                best_p, best_c = j, cost[j] + dv[j]
                ok_near = np.zeros(0, bool)
                if len(near):
                    ok_near = robot.edges_free(X[near], x_new)
                    cand = cost[near] + dv[near]
                    cand[~ok_near] = np.inf
                    a = int(np.argmin(cand))
                    if cand[a] < best_c:
                        best_p, best_c = int(near[a]), float(cand[a])
                parent[v] = best_p
                cost[v] = best_c
                kids[best_p].append(v)
                # (iii) rewire through x_new: X_near, and x_nearest if it is not x_new's parent
                if best_p != j:
                    cand_idx = np.append(near, j)
                    ok_c = np.append(ok_near, True)          # the extend edge, already checked
                else:
                    cand_idx, ok_c = near, ok_near
                if len(cand_idx):
                    newc = cost[v] + dv[cand_idx]
                    imp = ok_c & (newc < cost[cand_idx] - 1e-12) & (cand_idx != best_p)
                    for u, cu in zip(cand_idx[imp], newc[imp]):
                        u = int(u)
                        if cu >= cost[u] - 1e-12:
                            continue
                        kids[parent[u]].remove(u)
                        parent[u] = v
                        kids[v].append(u)
                        delta = cost[u] - cu
                        cost[u] = cu
                        stack = list(kids[u])
                        while stack:
                            w = stack.pop()
                            cost[w] -= delta
                            stack.extend(kids[w])
                is_goal_vertex[v] = in_goal(x_new, goal, goal_radius)
        if cps and it == cps[0]:
            cps.pop(0)
            gi = np.flatnonzero(is_goal_vertex[:n])
            out_cost.append(float(cost[gi].min()) if len(gi) else None)
            out_checks.append(robot.checks)
    return {"cost": out_cost, "checks": out_checks, "vertices": n}


__all__ = ["run_rrtstar", "radius", "BLOCK"]
