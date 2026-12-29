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
