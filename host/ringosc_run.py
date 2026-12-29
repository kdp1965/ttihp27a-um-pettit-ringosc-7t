#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""ringosc_run.py - measure the ring oscillator tile through a Tiny Tapeout demo board.

    python3 host/ringosc_run.py [--port auto] [--project tt_um_pettit_ringosc_7t] [--slot N]
                                [--window 200] [--selftest 1000000] [--divider] [--out results.json]

It needs mpremote.  It copies host/ringosc_host.py to the board, enables the project (--project:
the tile itself, or the micro container that holds it, with --slot the container's slot on
uio_in[1:0]), checks the edge counter against the RP's own clock (--selftest Hz; 0 skips it),
sweeps the 17 rings with a --window ms count each, runs the divider's taps on the 16-stage mux2
ring (--divider), prints the report (ringosc_host.report) and writes the raw frequencies to
--out as JSON.  --analyse FILE reruns the report on a saved file, without a board.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ringosc_host as rh

BOARD = '''
from ttboard.boot.demoboard_detect import DemoboardDetect
from ttboard.demoboard import DemoBoard
import machine
DemoboardDetect.probe(); tt = DemoBoard()
tt.shuttle.%(project)s.enable()
import ringosc_host
ro = ringosc_host.Ring(tt, slot=%(slot)s)
print("RESULT board", machine.freq(), tt.shuttle.run if hasattr(tt.shuttle, "run") else "?")
if %(selftest)d:
    print("RESULT selftest", %(selftest)d, ro.selftest(%(selftest)d, %(window)d))
for r, l, n in ringosc_host.rings():
    print("RESULT ring", r, l, n, ro.frequency(r, l, 3, %(window)d))
if %(divider)d:
    d = ro.divider(6, 1, %(window)d)
    for k in (64, 256, 1024, 4096, "uo_out1"):
        print("RESULT div", k, d[k])
ro.stop()
print("RESULT done")
'''


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", default="auto")
    ap.add_argument("--project", default="tt_um_pettit_ringosc_7t", help="the shuttle project to enable: the tile, or its micro container")
    ap.add_argument("--slot", type=int, default=None, help="the micro container's slot (uio_in[1:0]) the tile sits in")
    ap.add_argument("--window", type=int, default=200, help="ms of counting per ring")
    ap.add_argument("--selftest", type=int, default=1000000, help="Hz of the RP's clock to count first; 0 skips")
    ap.add_argument("--divider", action="store_true", help="also read the divider's four taps and uo_out[1] on the 16-stage mux2 ring")
    ap.add_argument("--out", default=None, help="write the frequencies as JSON")
    ap.add_argument("--analyse", default=None, help="report on a saved JSON file instead of a board")
    a = ap.parse_args()
    if a.analyse:
        saved = json.load(open(a.analyse))
        print(rh.report({(int(k.split(",")[0]), int(k.split(",")[1])): v for k, v in saved["rings"].items()}))
        if saved.get("divider"):
            print(rh.divider_report({(int(k) if k.isdigit() else k): v for k, v in saved["divider"].items()}))
        return
    mp = ["mpremote", "connect", a.port]
    subprocess.run(mp + ["cp", os.path.join(HERE, "ringosc_host.py"), ":/ringosc_host.py"], check=True, stdout=subprocess.DEVNULL)
    d = tempfile.mkdtemp(); script = os.path.join(d, "board.py")
    open(script, "w").write(BOARD % {"project": a.project, "slot": a.slot, "selftest": a.selftest, "window": a.window, "divider": int(a.divider)})
    out = subprocess.run(mp + ["run", script], capture_output=True, text=True)
    res = [l.split() for l in out.stdout.splitlines() if l.startswith("RESULT")]
    if not res or "Traceback" in out.stdout + out.stderr or not any(r[1] == "done" for r in res):
        print("\n".join(l for l in (out.stdout + out.stderr).splitlines() if not l.startswith("RESULT"))[-3000:])
        if not res:
            sys.exit("no result from the board")
    freq = {}; div = {}
    for r in res:
        if r[1] == "board":
            print("board: RP2 at %.0f MHz, shuttle %s, project %s%s" % (int(r[2]) / 1e6, r[3], a.project, "" if a.slot is None else ", slot %d" % a.slot))
        elif r[1] == "selftest":
            want, got = float(r[2]), float(r[3])
            print("self test: the counter reads %.1f Hz of a %.0f Hz clock (%+.4f%%)" % (got, want, (got / want - 1) * 100))
        elif r[1] == "ring":
            freq[(int(r[2]), int(r[3]))] = float(r[5])
        elif r[1] == "div":
            div[int(r[2]) if r[2].isdigit() else r[2]] = float(r[3])
    if freq:
        print(rh.report(freq))
    if div:
        print(rh.divider_report(div))
    if a.out:
        json.dump({"project": a.project, "slot": a.slot, "window_ms": a.window,
                   "rings": {"%d,%d" % k: v for k, v in freq.items()}, "divider": {str(k): v for k, v in div.items()}},
                  open(a.out, "w"), indent=1)
        print("written", a.out)


if __name__ == "__main__":
    main()
