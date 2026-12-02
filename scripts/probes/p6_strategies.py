#!/usr/bin/env python3
"""The reference for probe 6 (port plan §4 step 9, ADR-005 row 7): the iterated prisoner's dilemma with strategies
passed as functions, against scripts/probes/p6_strategies.cyr's function pointer + context form.

    python3 -I -B scripts/probes/p6_strategies.py > build/probes/p6_strategies.ref

sangha 1.1.0's `iterated_prisoners_dilemma(strategy1, strategy2, rounds)` (rust-old/src/game_theory.rs, read as text):
scores start at 0.0; each round, move1 = strategy1(prev2) and move2 = strategy2(prev1), with `None` before the first
round; the payoffs are `prisoners_dilemma()`'s cells. A strategy is an `FnMut`, so it may keep state across rounds:
three stateless ones are 1.1.0's (`tit_for_tat`, `always_cooperate`, `always_defect`), and three keep state the way a
closure would (grim trigger, alternation, and an Lcg-driven random choice), each created fresh for each game.
"""
import struct

M64 = (1 << 64) - 1
C, D = 0, 1
PD = [[(3.0, 3.0), (0.0, 5.0)], [(5.0, 0.0), (1.0, 1.0)]]


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def make(k, seed):
    """Strategy k as a fresh closure (None as the opponent's last move is None)."""
    if k == 0:
        return lambda last: C if last is None else last          # tit_for_tat
    if k == 1:
        return lambda last: C                                     # always_cooperate
    if k == 2:
        return lambda last: D                                     # always_defect
    if k == 3:
        state = {"betrayed": False}

        def grim(last):
            if last == D:
                state["betrayed"] = True
            return D if state["betrayed"] else C
        return grim
    if k == 4:
        state = {"n": 0}

        def alternate(last):
            m = C if state["n"] % 2 == 0 else D
            state["n"] += 1
            return m
        return alternate
    state = {"s": seed & M64}

    def random(last):
        state["s"] = (state["s"] * 6364136223846793005 + 1442695040888963407) & M64
        return D if (state["s"] >> 33) % 3 == 0 else C
    return random


def ipd(s1, s2, rounds):
    score1 = 0.0
    score2 = 0.0
    prev1 = prev2 = None
    h = 0xCBF29CE484222325
    for _ in range(rounds):
        m1 = s1(prev2)
        m2 = s2(prev1)
        p1, p2 = PD[m1][m2]
        score1 += p1
        score2 += p2
        prev1, prev2 = m1, m2
        h = ((h ^ (m1 * 2 + m2)) * 0x100000001B3) & M64
    return score1, score2, h


def lines():
    out = []
    for a in range(6):
        for b in range(6):
            for rounds in (0, 1, 2, 10, 100, 1000):
                s1, s2, h = ipd(make(a, 7 + a), make(b, 11 + b), rounds)
                out.append(f"= ipd {a} {b} {rounds} {bits(s1):016x} {bits(s2):016x} {h:016x}")
    return out


if __name__ == "__main__":
    assert ipd(make(0, 0), make(2, 0), 10)[:2] == (9.0, 14.0)    # 1.1.0's test: TFT vs always-defect over 10
    print("\n".join(lines()))
