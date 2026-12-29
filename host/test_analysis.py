#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""test_analysis.py - ringosc_host's analysis on made-up measurements: rings of known stage delays
behind a flop of a known limit, with noise.  python3 host/test_analysis.py"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ringosc_host as rh

D = {0: 0.030, 1: 0.050, 2: 0.040, 3: 0.048, 4: 0.055, 5: 0.055, 6: 0.070}    # ns per stage
O = 0.045                                                                       # the gate


def tile(flop_hz, noise=0.0, seed=1):
    """{(ring, len): Hz the divider reports} for a tile whose first flop halves above flop_hz and stops above 1.6 x it."""
    rnd = random.Random(seed)
    out = {}
    for r, l, n in rh.rings():
        f = 1e9 / (2 * (n * D[r] + O)) * (1 + rnd.uniform(-noise, noise))
        out[(r, l)] = 0.0 if f > 1.6 * flop_hz else f / 2 if f > flop_hz else f
    return out


def close(x, y, pct):
    return abs(x - y) <= pct / 100 * abs(y)


def main():
    fails = 0

    def check(cond, what):
        nonlocal fails
        if not cond:
            fails += 1; print("FAIL:", what)

    # 1. an ideal tile whose flop follows everything: every rung on the line, the delays exact
    f = tile(flop_hz=1e12)
    a = rh.analyse(f)
    check(a["ladder"]["rungs"] == [12, 10, 8, 6, 4, 2], "all rungs on the line: %s" % a["ladder"]["rungs"])
    check(close(a["ladder"]["d"], D[0], 0.1) and close(a["ladder"]["o"], O, 0.1), "ladder d %.4f o %.4f" % (a["ladder"]["d"], a["ladder"]["o"]))
    check(a["ladder"]["flop"] is None, "no flop limit on the ideal tile")
    for r in (1, 2, 3, 4, 5, 6):
        check(close(a["cells"][r]["d"], D[r], 0.1), "%s d %.4f" % (rh.RING[r], a["cells"][r]["d"]))
    check(close(a["cells"][2]["o"], O, 0.1), "nand2 overhead %.4f" % a["cells"][2]["o"])
    print(rh.report(f)); print()

    # 2. a flop that halves above 2.0 GHz and stops above 3.2: rungs 6 (2.22 GHz) halved, 4 (3.03) halved, 2 (4.76) stopped
    f = tile(flop_hz=2.0e9)
    a = rh.analyse(f)
    check(a["ladder"]["rungs"] == [12, 10, 8], "rungs on the line with a 2 GHz flop: %s" % a["ladder"]["rungs"])
    verdicts = {n: v for n, fp, fm, v in a["ladder"]["off"]}
    check(verdicts == {6: "every other edge", 4: "every other edge", 2: "stopped"}, "verdicts %s" % verdicts)
    lo, hi = a["ladder"]["flop"]
    check(close(lo, 1e9 / (2 * (8 * D[0] + O)), 0.1) and close(hi, 1e9 / (2 * (6 * D[0] + O)), 0.1), "flop between %.0f and %.0f MHz" % (lo / 1e6, hi / 1e6))
    check(close(a["ladder"]["d"], D[0], 0.1), "ladder d with three rungs %.4f" % a["ladder"]["d"])
    print(rh.report(f)); print()

    # 3. the same with 2% noise on every measurement: the same verdicts, the delays within 10%
    for seed in range(1, 21):
        f = tile(flop_hz=2.0e9, noise=0.02, seed=seed)
        a = rh.analyse(f)
        check(a["ladder"]["rungs"] == [12, 10, 8], "noisy seed %d rungs %s" % (seed, a["ladder"]["rungs"]))
        check(close(a["ladder"]["d"], D[0], 10), "noisy seed %d d %.4f" % (seed, a["ladder"]["d"]))
        check({n: v for n, fp, fm, v in a["ladder"]["off"]} == {6: "every other edge", 4: "every other edge", 2: "stopped"}, "noisy seed %d verdicts" % seed)
        for r in (2, 3, 4, 5, 6):
            check(close(a["cells"][r]["d"], D[r], 10), "noisy seed %d %s d %.4f" % (seed, rh.RING[r], a["cells"][r]["d"]))

    # 4. a partial sweep (one ring) and the divider report run without error
    rh.report({(2, 1): 5e8}); rh.report({(0, 5): 1.2e9, (0, 4): 1.4e9})
    print(rh.divider_report({64: 7812.5 * 64, 256: 7812.5 * 16, 1024: 7812.5 * 4, 4096: 7812.5, "uo_out1": 7812.5}))
    print("\n%d failures" % fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
