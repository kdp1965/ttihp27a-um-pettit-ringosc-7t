# Hardening log: the ring oscillator micro tile

The repository was set up on 2026-12-29 from ttihp27a-um-pettit-microcpu-7t (the flow, the
PDK overlay with Michael Bell's sg13cmos5l7t library, the 7T micro template, the GitHub
workflow that hardens on the runner), with `harden/configure.py` choosing the library: the
Makefile's `SCL` (default sg13cmos5l7t) picks the top, the sources, the library's own
checker settings and density, and the floorplan template.

## The design

README.md. Seventeen rings (an inverter ladder of six lengths, an FO4 inverter ring, and
nand2, nor2, a21oi, o21ai, mux2 at 8 and 16 stages), a 12-stage ripple divider of the
library's flops, seven flops on clk that time the start of a ring. The first RTL enabled a
ring by setting its constants and its gate together, and the nand2 ring in the bench ran at
four times its period: with every stage's constant input switching at once, every stage
flips at once and the ring sits in the mode where all stages toggle in step (an ideal-delay
simulation never leaves it; silicon would, but not instantly). Now the constants follow the
selection at once and the gate opens when the selection has stood for a full clock, so one
edge goes round.

Synthesis before the trimming: 436 cells, 2798 um2 in the 7T cells (56% of the 21-row
core), 424 cells, 3890 um2 in the PDK's (87% of the 16-row core's placeable area, too much).
Dropped for both: the xor2 rings (363 um2 of the PDK's cells), the 16-stage FO4 ring (its
FO1 twin is the ladder's 8-inverter rung, so one FO4 length gives the slope with load) and
the ladder's 14- and 16-inverter rungs. The kept cells: every `ro_*` instance survives
synthesis (the 72 dummy loads included: `(* keep *)` on the library cell inside each wrapper,
and Yosys does not merge kept cells).

## t1 / s1, the first hardens (2026-12-29)

The first attempt of each stopped: s1 (the PDK's cells) at the lint, compiling cells_7t.v,
because the two hardens had started together and shared harden/config_merged.json (each
run has its own config_<tag>.json now); t1 at the post-placement repair, with the resizer
trying to split the a21oi x16 ring's `nen` net (fanout 16, over the library's 10) and
stopping at RSZ-3006 because the loads, ring cells, are don't-touch. A don't-touch net must
never need a buffer: the constants now reach the stages through one kept buffer (and one
kept inverter for the complement) per eight stages, inside the ring, so no `ro_*` net has
more than eight loads.

### t1: tt_um_pettit_ringosc_7t, CLEAN

| | t1 |
|---|---|
| synthesis | 2575 um2 |
| utilization | 56.2% |
| standard cell area | 2,797 um2 |
| route DRC / Magic DRC / LVS / antenna | 0 / 0 / 0 / 0 |
| slew / cap / fanout | 0 / 0 / 0 |
| hold slack fast / typ / slow | +0.143 / +0.349 / +0.665 ns |
| setup slack, slow corner | +29.15 ns (the echo and selection paths; the rings are unconstrained) |
| hold buffers | 7 |
| router iterations | 42 74 31 0 |
| wire length | 4,256 um |

The container's gate (`make gate`): OK. The shuttle precheck: PASSED. The gate-level bench
on the library's models: the two tests that enable no ring pass, the four that do are
skipped (a zero-delay ring never settles). The rings came through the flow as drawn: in
the final netlist the instances named `ro_*` are 86 inverters (42 in the ladder, 8 in the
FO4 ring with its 24 loads, 12 making the complements), 41 nand2 (24 stages, 17 gates), 24
each of nor2, a21oi, o21ai and mux2, and the 12 constant buffers; 453 nets and instances
were set don't-touch, the resizer inserted one buffer elsewhere and the post-CTS hold
repair seven, on the selection flops.

### s1: tt_um_pettit_ringosc, the PDK's cells, CLEAN

| | s1 |
|---|---|
| synthesis | 3642 um2 |
| utilization | 79.6% |
| standard cell area | 3,883 um2 |
| route DRC / Magic DRC / LVS / antenna | 0 / 0 / 0 / 0 |
| slew / cap / fanout | 0 / 0 / 0 |
| hold slack fast / typ / slow | +0.263 / +0.521 / +0.992 ns |
| setup slack, slow corner | +29.34 ns |
| hold buffers | 3 |
| router iterations | 127 96 71 8 8 0 |
| wire length | 6,211 um |

The container's gate OK, the precheck PASSED, the gate-level bench 2 passed and 4 skipped
as on t1, the same 86 / 41 / 24 x 4 / 12 ring cells in the netlist, 453 don't-touch, seven
buffers inserted in five nets outside the rings and three hold buffers. The same rings
take 3883 um2 of the 16-row core against 2797 of the 21-row 7T core (72%), the ratio of the
two libraries' cell areas on this cell mix. Nothing is promoted: the two tiles are for a
micro-tile container of Ken's own, assembled from these runs' views when that is built.

## What the liberties predict for the divider's first flop (2026-12-29)

Ken asked whether the first flop of the ripple chain can follow a ring in the GHz. From the
typical-corner tables, a toggle flop's shortest period is clock-to-Q plus the inverter plus
setup:

| | PDK dfrbpq_1 | 7T dfrtp_1 |
|---|---|---|
| clock-to-Q, clean clock edge, smallest load in the table | 0.156 ns (slew 0.019, 1 fF) | 0.115 ns (slew 0.001, 20 fF) |
| clock-to-Q at a 0.06 ns clock edge | about 0.19 | 0.318 |
| setup, small slews | 0.112 | 0.33 rise / 0.17 fall |
| toggle limit from those | about 2.9 GHz (1.9 slow, 4.2 fast) | 1.2 GHz by the tables; not credible, see below |
| inverter at fanout 1 (extrapolated below the table's first load for 7T) | 0.047 ns | 0.025 ns |
| the ladder's rungs, 3 to 13 inversions | 0.30 to 1.3 ns: 3.3 GHz down to 0.75 | 0.2 to 0.8 ns: 5 GHz down to 1.3 |
| the typed rings, 8 and 16 stages | 0.4 to 1.1 GHz | 0.5 to 1.5 GHz |

So the ladder's short rungs run past any plausible flop limit in both libraries, which is
what they are for, and the typed rings stay under it. Past the limit a toggle flop does not
stop: it misses every other edge (the count halves), goes erratic, or, when the clock pulse
is under its minimum width, ignores the clock (the count stops). All three leave the line
the long rungs draw; the last rung on the line gives the flop's limit.

The 7T flop's tables themselves are the finding. Its setup tables are not monotonic
(0.387, 0.280, 0.281, 0.352 down one column), hold constant values that repeat at the
table's far end (0.656667, 1.323333, 2.323333: a search that hit its window), and at the
slow corner give a fall setup of 1.53 ns for clean edges and 0.037 ns for the slowest data
edge. Its `min_pulse_width` is 2.334 ns on both phases, the same window bound: taken
literally the flop may not be clocked above 214 MHz. Its hold tables sit on a 0.01 ns
floor with spikes to 0.49 at large slews, where the PDK's flop has the negative hold (-0.06
to -0.4 ns) a real master-slave flop shows: a 0.1 ns pessimism on every hold path, which
is a good part of why the 7T glyph needed 73 to 78 hold buffers at the 0.25 ns
uncertainty. And clock-to-Q grows by 0.74 ns when the clock edge slows from 0.001 to
0.24 ns (the PDK's grows by 0.34 ns over 0.02 to 2.5 ns): a slope of three, which is
either a characterization reference problem or a clock input the flop should not have. The
delay tables' smallest load is 20 fF against input capacitances of 4.5 fF, so every
fanout-1 and fanout-2 delay the tools use is an extrapolation. These go to Michael with
the rest (the glyph-7t repository's list); the ring tile is the way to find out what the
flop really does.

## The host side (2026-12-29)

`host/ringosc_host.py` (the board) and `host/ringosc_run.py` (the computer, through
mpremote): a PIO state machine counts the rising edges of `uo_out[0]` (`wait 1 pin; wait 0
pin; jmp x--`: three PIO cycles a period, so the pin may run to about 40 MHz at a 125 to
150 MHz system clock; at the /4096 tap a 5 GHz ring is 1.2 MHz), the RP2 times the window
with `ticks_us` around the state machine's start and stop (a few microseconds of jitter in
200 ms), and the count times the ratio is the ring. The analysis fits the ladder from its
two longest rungs down, takes a rung as on the line within 10% of the line's prediction
and names the rest halved, erratic or stopped; `host/test_analysis.py` runs it on made-up
tiles (30 ps inverters, a flop that halves above 2 GHz and stops above 3.2, 2% noise over
twenty seeds) and recovers the delays within 10% and the limit exactly. The module
compiles under mpy-cross 1.29 and has not met a board: `selftest` is the first thing to
run on one (it counts the RP2's own project clock on the clk pin, no chip needed), and
`tt.pins.uo_out0.raw_pin` / `tt.pins.rp_projclk.raw_pin` are the SDK names it relies on.
