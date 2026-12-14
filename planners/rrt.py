# =============================================================================
# DO NOT EDIT. This kit file is replaced by the original when your submission
# is graded (236767 HW2, kit version 1.1).
# =============================================================================
"""RRT of Lecture 5 with goal biasing and the extend rules E1 and E2 (exercises Ex3 and Ex4).

In each iteration RRT samples x_rand, finds the tree vertex x_near nearest to x_rand, and
extends the tree from x_near toward x_rand:
  goal biasing  with probability p_bias, x_rand is a goal sample (the goal configuration, or a
                uniform point of the goal disc); otherwise x_rand is uniform in the C-space;
  E1            x_new = x_rand: connect x_near all the way to x_rand, if the edge is valid;
  E2            a step of length (at most) eta: x_new = x_rand if |x_rand - x_near| <= eta, and
                otherwise the point at distance eta from x_near toward x_rand; add it if valid.
The robot's check_new counts the checks of the extend step (see robots/).

Two random streams. The coin "is this iteration a goal sample?" (and the point of the goal disc)
comes from its own stream, coin_rng; the uniform samples come from rng. So one seed gives the
same sequence of uniform samples whatever p_bias is: two runs that differ only in p_bias are
paired, and differ only in the goal samples between the uniform ones. The uniform samples are
drawn in blocks of 4096 (faster; the sequence is the same as one at a time).

Goal. A goal configuration (Ex3): the run stops as soon as x_new is the goal (stop="goal").
A goal disc of radius goal_radius around a point (Ex4): a vertex in the disc is a solution, and
the run goes on for the given number of iterations (stop="iterations"), recording the cost of
the best solution in the tree at each checkpoint.

    run_rrt(robot, start, goal, extend, p_bias, eta, rng, coin_rng, ...) -> dict

Seeds: the kit runs seed s with rng = default_rng(s) and coin_rng = default_rng(10**6 + s).
"""
from __future__ import annotations

import math

import numpy as np

BLOCK = 4096


class Sampler:
    """x_rand for each iteration: (point, validity of the point or None if unknown, is_goal)."""

    def __init__(self, robot, goal, goal_radius, p_bias, rng, coin_rng):
        self.robot, self.goal, self.goal_radius = robot, np.asarray(goal, float), goal_radius
        self.p_bias, self.rng, self.coin = p_bias, rng, coin_rng
        self.buf, self.ok, self.i = None, None, BLOCK

    def next(self):
        if self.coin.random() < self.p_bias:
            if not self.goal_radius:
                return self.goal, True, True
            a = 2 * math.pi * self.coin.random()
            rr = self.goal_radius * math.sqrt(self.coin.random())
            return self.goal + rr * np.array([math.cos(a), math.sin(a)]), None, True
        if self.i >= BLOCK:
            self.buf, self.ok = self.robot.uniform_block(self.rng, BLOCK)
            self.i = 0
        x, ok = self.buf[self.i], bool(self.ok[self.i])
        self.i += 1
        return x, ok, False


def steer(x_near, x_rand, dist, extend, eta):
    """x_new of the extend rule, and whether it is x_rand itself."""
    if extend == "E1" or dist <= eta:
        return x_rand, True
    return x_near + eta * (x_rand - x_near) / dist, False


def in_goal(x, goal, goal_radius):
    return bool(np.sum((x - goal) ** 2) <= goal_radius ** 2)


def run_rrt(robot, start, goal, extend, p_bias, eta, rng, coin_rng, goal_radius=0.0, stop="goal",
            max_checks=400_000, iterations=None, checkpoints=()):
    """One RRT run. stop="goal": until x_new is the goal configuration or the robot has spent
    max_checks checks. stop="iterations": exactly `iterations` iterations, with the best cost and
    the checks recorded at each checkpoint."""
    if extend not in ("E1", "E2"):
        raise ValueError(f"extend must be E1 or E2, not {extend!r}")
    goal = np.asarray(goal, float)
    sampler = Sampler(robot, goal, goal_radius, p_bias, rng, coin_rng)
    robot.checks = 0
    V = np.zeros((BLOCK, robot.dim))
    V[0] = start
    nv = 1
    parent = [-1]
    cost = [0.0]
    goal_vertices = []
    cps = list(checkpoints)
    out_cost, out_checks = [], []
    it = 0
    while True:
        if stop == "goal" and robot.checks >= max_checks:
            break
        if stop == "iterations" and it >= iterations:
            break
        it += 1
        x_rand, rand_ok, is_goal = sampler.next()
        dd = np.linalg.norm(V[:nv] - x_rand, axis=1)
        k = int(np.argmin(dd))
        if dd[k] > 1e-12:
            x_new, is_rand = steer(V[k], x_rand, dd[k], extend, eta)
            if robot.check_new(V[k], x_new, rand_ok if is_rand else None):
                if nv == len(V):
                    V = np.concatenate([V, np.zeros_like(V)])
                V[nv] = x_new
                parent.append(k)
                cost.append(cost[k] + float(np.linalg.norm(x_new - V[k])))
                nv += 1
                if stop == "goal" and is_goal and is_rand and not goal_radius:
                    return {"ok": True, "checks": robot.checks, "iterations": it, "vertices": nv, "cost": cost[-1]}
                if goal_radius and in_goal(x_new, goal, goal_radius):
                    goal_vertices.append(nv - 1)
                    if stop == "goal":
                        return {"ok": True, "checks": robot.checks, "iterations": it, "vertices": nv,
                                "cost": cost[-1]}
        if cps and it == cps[0]:
            cps.pop(0)
            out_cost.append(min(cost[v] for v in goal_vertices) if goal_vertices else None)
            out_checks.append(robot.checks)
    if stop == "goal":
        return {"ok": False, "checks": robot.checks, "iterations": it, "vertices": nv, "cost": None}
    return {"cost": out_cost, "checks": out_checks, "vertices": nv}
