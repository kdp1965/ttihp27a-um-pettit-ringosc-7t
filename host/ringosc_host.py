# SPDX-License-Identifier: Apache-2.0
"""ringosc_host.py - the host side of the ring oscillator micro tile (tt_um_pettit_ringosc_7t
and tt_um_pettit_ringosc), in MicroPython for the RP2 of a Tiny Tapeout demo board.  The
analysis at the bottom is plain Python and runs on a computer too (ringosc_run.py).

The tile holds 17 ring oscillators, one running at a time, behind a 12-stage ripple divider
built from the library's flop:

    RING = ui_in[2:0]   LEN = ui_in[5:3]   the ring
    0                   0..5               2, 4, 6, 8, 10, 12 inverters (the ladder)
    1                   0                  8 inverters, each loaded by three more (FO4)
    2, 3, 4, 5, 6       0 / 1              8 / 16 nand2, nor2, a21oi, o21ai, mux2
    DIV = ui_in[7:6]: uo_out[0] is the ring divided by 64, 256, 1024 or 4096; uo_out[1] by 4096

rst_n high runs the selected ring.  The selection must have been on ui_in for two clocks
before the gate opens (clk only times the start), and the ring then runs without a clock.
The host counts the edges on uo_out[0] over a measured window with a PIO state machine and
multiplies by the divider's ratio.

    from ttboard.boot.demoboard_detect import DemoboardDetect
    from ttboard.demoboard import DemoBoard
    DemoboardDetect.probe(); tt = DemoBoard()
    tt.shuttle.tt_um_pettit_ringosc_7t.enable()        # or the micro container that holds it
    import ringosc_host
    ro = ringosc_host.Ring(tt)                         # Ring(tt, slot=2): the container's slot on uio_in[1:0]
    print(ro.selftest(1000000))                        # the counter on the RP's own 1 MHz: no chip needed
    print(ro.frequency(2, 1) / 1e6, "MHz")             # the 16-stage nand2 ring
    f = ro.sweep()                                     # every ring, {(ring, len): Hz}
    print(ringosc_host.report(f))                      # the delays they give, and where the flop stops

What the numbers mean.  A ring of N stages and the nand2 that closes it has the period
T = 2 (N d + o): d the stage delay, o the gate's.  Two lengths of one cell give
d = (T16 - T8) / 16 with o cancelled.  The ladder's rungs lie on a line whose slope is
2 d(inverter); the divider's first flop toggles at the ring's own frequency, so the rungs
too fast for it fall off the line (the count halves when it catches every other edge, goes
erratic, or stops when the pulse is under its minimum width), and the last rung on the
line gives the flop's limit.  If the flop missed edges on EVERY rung the ladder would still
look straight, at half the frequency: compare the inverter against the nand2 and the
liberty's predictions (HARDEN.md) before believing a surprisingly slow ladder.
"""
import time

try:
    import rp2
    from machine import Pin
except ImportError:                 # a computer: the analysis only
    rp2 = None

RING = {0: "inverter", 1: "inverter FO4", 2: "nand2", 3: "nor2", 4: "a21oi", 5: "o21ai", 6: "mux2"}
STAGES = {0: (2, 4, 6, 8, 10, 12), 1: (8,), 2: (8, 16), 3: (8, 16), 4: (8, 16), 5: (8, 16), 6: (8, 16)}
DIV = (64, 256, 1024, 4096)


def rings():
    """(ring, len, stages) for the 17 rings."""
    out = []
    for ring in sorted(STAGES):
        for ln, n in enumerate(STAGES[ring]):
            out.append((ring, ln, n))
    return out


def select(ring, length, div=3):
    """The ui_in byte for a ring and a divider tap."""
    return (ring & 7) | ((length & 7) << 3) | ((div & 3) << 6)


if rp2:
    @rp2.asm_pio()
    def _edges():
        """x counts down once per rising edge of the pin; the count is -x."""
        wrap_target()
        wait(1, pin, 0)
        wait(0, pin, 0)
        jmp(x_dec, "n")
        label("n")
        wrap()


class Ring:
    """The tile through the demo board.  sm_id: the first of two PIO state machines (4 = PIO1's first:
    the pin numbers above 31 of the RP2350 boards need PIO1 based at GPIO 16, as the MicroCPU host does)."""

    def __init__(self, tt, slot=None, sm_id=4):
        from ttboard.mode import RPMode
        self.tt = tt
        tt.clock_project_stop()
        tt.mode = RPMode.ASIC_RP_CONTROL
        if slot is not None:                        # the generic micro container: its slot select
            tt.uio_oe_pico.value = 0x03
            tt.uio_in.value = slot & 3
        try:
            rp2.PIO(sm_id // 4).gpio_base(Pin(16))
        except AttributeError:                      # an RP2040 board: every pin is below 32
            pass
        self.sm_id = sm_id
        self.sm0 = rp2.StateMachine(sm_id, _edges, in_base=tt.pins.uo_out0.raw_pin)
        self.sm1 = rp2.StateMachine(sm_id + 1, _edges, in_base=tt.pins.uo_out1.raw_pin)
        self.stop()

    def stop(self):
        """rst_n low: the gate shut, the constants off, the divider cleared."""
        self.tt.reset_project(True)

    def start(self, ring, length, div=3):
        """Select a ring and run it: the selection on ui_in, rst_n released, the two clocks the gate waits for."""
        self.tt.reset_project(True)
        self.tt.ui_in.value = select(ring, length, div)
        self.tt.reset_project(False)
        self.tt.clock_project_once()
        self.tt.clock_project_once()

    def count(self, window_ms=200, sm=None):
        """Rising edges on uo_out[0] (sm1: uo_out[1]) in about window_ms: (edges, seconds)."""
        sm = sm or self.sm0
        sm.active(0)
        sm.restart()
        sm.exec("set(x, 0)")
        while sm.rx_fifo():
            sm.get()
        t0 = time.ticks_us()
        sm.active(1)
        time.sleep_ms(window_ms)
        sm.active(0)
        t1 = time.ticks_us()
        sm.exec("mov(isr, x)")
        sm.exec("push()")
        return (-sm.get()) & 0xFFFFFFFF, time.ticks_diff(t1, t0) / 1e6

    def frequency(self, ring, length, div=3, window_ms=200):
        """The ring's frequency in Hz as the divider reports it (0 when nothing toggles)."""
        self.start(ring, length, div)
        edges, s = self.count(window_ms)
        self.stop()
        return edges / s * DIV[div]

    def sweep(self, window_ms=200):
        """Every ring at the /4096 tap: {(ring, len): Hz}."""
        return {(r, l): self.frequency(r, l, 3, window_ms) for r, l, n in rings()}

    def divider(self, ring=6, length=1, window_ms=200):
        """The divider's taps on a slow ring: {64: Hz on the pin, 256: ..., 1024: ..., 4096: ..., 'uo_out1': ...}.
        Each tap should read a quarter of the one before it, and uo_out[1] the same as the /4096 tap."""
        out = {}
        for div in range(4):
            self.start(ring, length, div)
            e, s = self.count(window_ms)
            out[DIV[div]] = e / s
        self.start(ring, length, 3)
        e, s = self.count(window_ms, self.sm1)
        out["uo_out1"] = e / s
        self.stop()
        return out

    def selftest(self, hz=1000000, window_ms=200):
        """Count the RP's own project clock at hz: the counter and the window, with or without a chip."""
        self.stop()
        sm = rp2.StateMachine(self.sm_id + 2, _edges, in_base=self.tt.pins.rp_projclk.raw_pin)
        self.tt.clock_project_PWM(hz)
        time.sleep_ms(20)
        e, s = self.count(window_ms, sm)
        self.tt.clock_project_stop()
        sm.active(0)
        return e / s


# ---- the analysis: plain Python ----------------------------------------------------------

def _line(points):
    """Least squares T = a n + b through [(n, T)], two or more points."""
    m = len(points)
    sx = sum(p[0] for p in points); sy = sum(p[1] for p in points)
    sxx = sum(p[0] * p[0] for p in points); sxy = sum(p[0] * p[1] for p in points)
    a = (m * sxy - sx * sy) / (m * sxx - sx * sx)
    return a, (sy - a * sx) / m


def analyse(freq, tol=0.10):
    """freq: {(ring, len): Hz} from sweep().  Returns a dict:
       rows      [(ring, len, stages, period_ns or None, Hz)] for every ring measured
       ladder    {'d': inverter delay ns, 'o': gate overhead ns, 'rungs': [stages on the line],
                  'off': [(stages, predicted Hz, measured Hz, verdict)], 'flop': (Hz followed, Hz not followed) or None}
       cells     {ring: {'d': stage delay ns, 'o': overhead ns}} for the FO4 ring and the typed rings
    A rung is on the line when its frequency is within tol of the line's prediction."""
    rows = []
    for r, l, n in rings():
        f = freq.get((r, l))
        if f is None:
            continue
        rows.append((r, l, n, 1e9 / f if f > 0 else None, f))
    out = {"rows": rows, "ladder": None, "cells": {}}
    lad = sorted([(n, 1e9 / f) for r, l, n, T, f in rows if r == 0 and f > 0], reverse=True)
    if len(lad) >= 2:
        on = lad[:2]
        a, b = _line(on)
        off = []
        for n, T in lad[2:]:
            tp = a * n + b
            ratio = tp / T                              # measured frequency over the line's
            if abs(ratio - 1) <= tol and not off:
                on.append((n, T)); a, b = _line(on)
            else:
                verdict = ("on the line again" if abs(ratio - 1) <= tol else "every other edge" if abs(ratio - 0.5) <= tol
                           else "stopped" if ratio < 0.05 else "erratic")
                off.append((n, 1e9 / tp, 1e9 / T, verdict))
        for r, l, n, T, f in rows:
            if r == 0 and f == 0:
                off.append((n, 1e9 / (a * n + b), 0.0, "stopped"))
        off.sort(reverse=True)
        o = b / 2
        flop = None
        if off:
            flop = (1e9 / on[-1][1], off[0][1])
        out["ladder"] = {"d": a / 2, "o": o, "rungs": [n for n, T in on], "off": off, "flop": flop}
        T = freq.get((1, 0))
        if T:
            out["cells"][1] = {"d": (1e9 / T / 2 - o) / 8, "o": o}
    for r in (2, 3, 4, 5, 6):
        f8 = freq.get((r, 0)); f16 = freq.get((r, 1))
        if f8 and f16:
            t8 = 1e9 / f8; t16 = 1e9 / f16
            d = (t16 - t8) / 16
            out["cells"][r] = {"d": d, "o": t8 / 2 - 8 * d}
    return out


def report(freq, tol=0.10):
    """The sweep as text: a table of the rings, then the delays and the flop's limit."""
    a = analyse(freq, tol)
    lines = ["%-14s %6s %10s %9s %9s" % ("ring", "stages", "period ns", "MHz", "ps/stage")]
    lad = a["ladder"]
    for r, l, n, T, f in a["rows"]:
        ps = ""
        if r == 0 and lad and n in lad["rungs"]:
            ps = "%.1f" % ((T / 2 - lad["o"]) / n * 1000)
        elif r in a["cells"] and (r != 0):
            ps = "%.1f" % (a["cells"][r]["d"] * 1000)
        lines.append("%-14s %6d %10s %9s %9s" % (RING[r], n, "%.4f" % T if T else "-", "%.2f" % (f / 1e6), ps))
    if lad:
        lines.append("inverter: %.1f ps per stage from the %d-rung line (%s stages; the gate adds %.1f ps)" % (
            lad["d"] * 1000, len(lad["rungs"]), ", ".join(str(n) for n in sorted(lad["rungs"])), lad["o"] * 1000))
        if lad["flop"]:
            lines.append("the divider's first flop follows %.0f MHz and not %.0f MHz:" % (lad["flop"][0] / 1e6, lad["flop"][1] / 1e6))
            for n, fp, fm, verdict in lad["off"]:
                lines.append("  %2d stages: the line predicts %.0f MHz, the count says %.0f (%s)" % (n, fp / 1e6, fm / 1e6, verdict))
        else:
            lines.append("every rung is on the line: the flop follows the whole ladder, to %.0f MHz" % (max(f for r, l, n, T, f in a["rows"] if r == 0) / 1e6))
    if 1 in a["cells"] and lad:
        lines.append("inverter at fanout 4: %.1f ps, %.2f times the ladder's" % (a["cells"][1]["d"] * 1000, a["cells"][1]["d"] / lad["d"]))
    for r in (2, 3, 4, 5, 6):
        if r in a["cells"]:
            lines.append("%s: %.1f ps per stage (8 and 16 stages; overhead %.1f ps)" % (RING[r], a["cells"][r]["d"] * 1000, a["cells"][r]["o"] * 1000))
    return "\n".join(lines)


def divider_report(d):
    """divider()'s result as text: each tap against the one before, and uo_out[1] against the /4096 tap."""
    lines = []
    prev = None
    for ratio in DIV:
        f = d.get(ratio)
        if f is None:
            continue
        s = "/%-4d %10.1f Hz on the pin, ring %.2f MHz" % (ratio, f, f * ratio / 1e6)
        if prev:
            s += "  (%.3f of the previous tap; 0.250 expected)" % (f / prev)
        lines.append(s); prev = f
    if "uo_out1" in d and 4096 in d and d[4096]:
        lines.append("uo_out[1] %10.1f Hz, %.4f of the /4096 tap (1.0000 expected)" % (d["uo_out1"], d["uo_out1"] / d[4096]))
    return "\n".join(lines)
