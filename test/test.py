# SPDX-FileCopyrightText: © 2026 Ken Pettit
# SPDX-License-Identifier: Apache-2.0
"""The bench selects every ring and measures what comes out of the divider.

At RTL (SIM_RING) the cell wrappers are behavioural gates with the delays below, so every
ring has a known period 2 * (N * d_kind + d_nand2) and the measured period of uo_out[0],
divided by the DIV ratio, must match it: that checks every ring's stage count, the enable
decode, the AND of the ring outputs and the divider's taps. At gate level (GATES=yes) the
library's models have no delays and an enabled ring would never settle, so only the
configurations that enable no ring are driven: reset, the echo and the idle selections.
"""
import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Edge, Timer, with_timeout
from cocotb.utils import get_sim_time

GATES = os.environ.get("GATES") == "yes"

# cells_*.v under SIM_RING, ns
DELAY = {0: 0.10, 1: 0.10, 2: 0.12, 3: 0.14, 4: 0.16, 5: 0.16, 6: 0.22, 7: 0.24}
NAND2 = 0.12
KIND = {0: "inverter ladder", 1: "inverter FO4", 2: "nand2", 3: "nor2", 4: "a21oi",
        5: "o21ai", 6: "mux2", 7: "xor2"}
RATIO = {0: 64, 1: 256, 2: 1024, 3: 4096}


def expected_period(kind, n):
    return 2 * (n * DELAY[kind] + NAND2)


def select(ring, length, div=0):
    return ring | (length << 3) | (div << 6)


def rings():
    """(ring, len, kind, stages) of every ring"""
    for k in range(6):
        yield 0, k, 0, 2 * (k + 1)
    yield 1, 0, 1, 8
    for kind in range(2, 7):
        yield kind, 0, kind, 8
        yield kind, 1, kind, 16


def idle():
    """(ring, len) selections with no ring behind them"""
    yield from ((0, 6), (0, 7), (1, 1), (1, 5), (7, 0), (7, 1), (7, 7))
    for ring in range(2, 7):
        yield from ((ring, 2), (ring, 5), (ring, 7))


CLK = 20  # ns, the host clock of the bench


def bit(dut, b):
    return (int(dut.uo_out.value) >> b) & 1


async def rising(dut, b):
    prev = bit(dut, b)
    while True:
        await Edge(dut.uo_out)
        cur = bit(dut, b)
        if prev == 0 and cur == 1:
            return
        prev = cur


async def period_ns(dut, b, cycles=2, timeout_ns=200000):
    """the period of uo_out[b], over `cycles` of it"""
    await with_timeout(rising(dut, b), timeout_ns, "ns")
    t0 = get_sim_time(unit="ps")
    for _ in range(cycles):
        await with_timeout(rising(dut, b), timeout_ns, "ns")
    return (get_sim_time(unit="ps") - t0) / 1000.0 / cycles


def clock(dut):
    """the host clock; once per test (cocotb ends a test's tasks with the test)"""
    cocotb.start_soon(Clock(dut.clk, CLK, unit="ns").start())


async def start(dut, ui):
    """select ui, release reset: the ring starts two clocks later"""
    dut.rst_n.value = 0
    dut.ui_in.value = ui
    await Timer(5, unit="ns")
    dut.rst_n.value = 1


async def stop(dut):
    dut.rst_n.value = 0
    await Timer(5, unit="ns")


async def still(dut, ns):
    """uo_out[1:0] stay 0 for ns"""
    for _ in range(4):
        await Timer(ns / 4, unit="ns")
        assert int(dut.uo_out.value) & 3 == 0, "uo_out[1:0] = %d" % (int(dut.uo_out.value) & 3)


@cocotb.test()
async def test_reset_and_echo(dut):
    """in reset nothing oscillates, and uo_out[7:2] echo ui_in[7:2]"""
    clock(dut)
    dut.rst_n.value = 0
    for ui in (0x00, 0xff, 0x1a, 0xe5, select(0, 0), select(4, 1, 2)):
        dut.ui_in.value = ui
        await Timer(20, unit="ns")
        assert int(dut.uo_out.value) >> 2 == ui >> 2, "echo of 0x%02x: 0x%02x" % (ui, int(dut.uo_out.value))
        await still(dut, 100)


@cocotb.test()
async def test_idle_selections(dut):
    """a RING/LEN with no ring behind it leaves the divider at 0 with rst_n high"""
    clock(dut)
    for ring, length in idle():
        await start(dut, select(ring, length, 3))
        await still(dut, 200)
        assert int(dut.uo_out.value) >> 2 == select(ring, length, 3) >> 2
        await stop(dut)


@cocotb.test(skip=GATES)
async def test_every_ring(dut):
    """every ring's period, through the /64 tap, against the model"""
    clock(dut)
    for ring, length, kind, n in rings():
        await start(dut, select(ring, length, 0))
        t = await period_ns(dut, 0, cycles=3) / RATIO[0]
        want = expected_period(kind, n)
        dut._log.info("RING %d LEN %d: %s, %d stages: %.4f ns (model %.4f)" % (ring, length, KIND[kind], n, t, want))
        assert abs(t - want) <= 0.005 * want + 0.001, "%s x%d: %.4f ns, %.4f expected" % (KIND[kind], n, t, want)
        await stop(dut)
        await still(dut, 20)


@cocotb.test(skip=GATES)
async def test_divider_taps(dut):
    """the four DIV ratios on uo_out[0], and /4096 on uo_out[1], on the slowest ring"""
    clock(dut)
    want = expected_period(0, 12)
    for div, ratio in RATIO.items():
        await start(dut, select(0, 5, div))
        t = await period_ns(dut, 0, cycles=1)
        assert abs(t / ratio - want) <= 0.005 * want, "DIV %d: %.3f ns / %d = %.4f, %.4f expected" % (div, t, ratio, t / ratio, want)
        await stop(dut)
    await start(dut, select(0, 5, 0))
    t = await period_ns(dut, 1, cycles=1)
    assert abs(t / 4096 - want) <= 0.005 * want, "uo_out[1]: %.3f ns / 4096 = %.4f" % (t, t / 4096)
    await stop(dut)


@cocotb.test(skip=GATES)
async def test_reset_restarts(dut):
    """reset in the middle of a run clears the divider; the ring restarts after it"""
    clock(dut)
    await start(dut, select(2, 0, 0))
    await period_ns(dut, 0)
    dut.rst_n.value = 0
    await Timer(1, unit="ns")
    assert int(dut.uo_out.value) & 3 == 0
    await still(dut, 100)
    dut.rst_n.value = 1
    t = await period_ns(dut, 0) / 64
    assert abs(t - expected_period(2, 8)) <= 0.005 * expected_period(2, 8)
    await stop(dut)


@cocotb.test(skip=GATES)
async def test_change_while_running(dut):
    """a new selection while running: the old ring stops at once, the new one starts clean"""
    clock(dut)
    await start(dut, select(4, 1, 0))
    await period_ns(dut, 0)
    dut.ui_in.value = select(6, 0, 0)
    await Timer(2 * CLK + 5, unit="ns")
    t = await period_ns(dut, 0) / 64
    want = expected_period(6, 8)
    assert abs(t - want) <= 0.005 * want, "mux2 x8 after a change: %.4f ns, %.4f expected" % (t, want)
    await stop(dut)
