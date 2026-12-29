# Ring oscillators of a cell library, in a micro tile

An IHP sg13cmos5l micro tile (86.4 x 68.0 um, eight inputs, eight outputs) that measures
the cells of a standard cell library in silicon: seventeen ring oscillators, each built from
one cell, selected one at a time and divided down to a pin by the library's own flops. The
same design is built twice, from [Michael Bell's seven-track library
sg13cmos5l7t](https://github.com/MichaelBell/ihp-cmos5l-7t) (`tt_um_pettit_ringosc_7t`, the
top named in info.yaml) and from the PDK's own sg13cmos5l_stdcell cells
(`tt_um_pettit_ringosc`), so that the two tiles can sit side by side in one of the shuttle's
micro-tile containers and be read with the same host code. It is the measuring instrument of
the A/B between the libraries that [ttihp27a-um-pettit-microcpu-7t](../ttihp27a-um-pettit-microcpu-7t)
and [ttihp27a-um-pettit-glyph-7t](https://github.com/kdp1965/ttihp27a-um-pettit-glyph-7t)
set up: a design that runs at speed proves the library works; this one says how fast its
cells are.

## What is on the tile

| RING | LEN | the ring | what it gives |
|---|---|---|---|
| 0 | 0..5 | 2, 4, 6, 8, 10, 12 inverters | the inverter's delay at fanout 1 from the slope of period against length, the gate's overhead from the intercept, and the frequency at which the divider's first flop stops following, where the short rungs leave the line |
| 1 | 0 | 8 inverters, every stage loaded with three more inverter inputs | the inverter at fanout 4, against the ladder's 8: the delay's slope with load |
| 2 | 0, 1 | 8 and 16 nand2 | the cell's delay, the gate overhead cancelled between the two lengths |
| 3 | 0, 1 | 8 and 16 nor2 | |
| 4 | 0, 1 | 8 and 16 a21oi | the cells the synthesizer builds most logic from |
| 5 | 0, 1 | 8 and 16 o21ai | |
| 6 | 0, 1 | 8 and 16 mux2, the select input in the loop | |

Every ring is a chain of inverting stages of one cell closed through a nand2 gate, the
smallest drive of each cell in its library (the 7T library's `_0` where it has one, the PDK's
`_1`). The constant inputs a cell needs to invert (the nand2's second input high, the
a21oi's A2 high and B1 low, the mux2's data inputs 1 and 0, ...) come from the ring's own
selection, so there is no tie cell in a ring. The period is 2 (N d + o): N stages of delay d
and the gate's own delay with the output's loading, o, the same for both lengths of a kind.

The twelve-stage ripple divider that follows the selected ring is built from the library's
flop with asynchronous clear (`dfrtp_1`, the PDK's `dfrbpq_1`), and its first stage toggles
at the ring's own frequency: the sweep down the ladder is the flop test. Where the measured
period stops falling in step with the ring's length, the flop has stopped following.

## Pins

| | |
|---|---|
| `ui_in[2:0]` | RING |
| `ui_in[5:3]` | LEN (a RING/LEN with no ring behind it leaves the divider at 0) |
| `ui_in[7:6]` | DIV: `uo_out[0]` is the ring divided by 64, 256, 1024 or 4096 |
| `uo_out[0]` | the ring divided by DIV |
| `uo_out[1]` | the ring divided by 4096 |
| `uo_out[7:2]` | `ui_in[7:2]` echoed |
| `rst_n` | low: every ring off, the divider cleared. High: the selected ring runs |
| `clk` | any frequency: times the start of a ring, two clocks after reset or a new selection |

The host counts the divided clock on `uo_out[0]` (the RP2040's PWM input counter or a PIO
program over a timed window, or a logic analyzer) and multiplies by the ratio. A ring runs
somewhere between a few hundred MHz and a few GHz, so divided by 1024 it is under 5 MHz on
the pin. The start is timed by `clk` so that only the gate opens into a settled chain: the
constants and the gate switched together would flip every stage at once, and a ring can run
for a while in the mode where all its stages toggle in step.

## The two builds

```
make -C harden pdk                               # pdk/: the ciel PDK + the 7T library
make -C harden harden TAG=t1                     # tt_um_pettit_ringosc_7t on sg13cmos5l7t
make -C harden harden TAG=s1 SCL=sg13cmos5l_stdcell   # tt_um_pettit_ringosc on the PDK's cells
make -C harden gate|precheck|gl RUN=runs/t1 [SCL=...] # the container's gate, the shuttle precheck, the gate-level bench
cd test && make [SCL=sg13cmos5l_stdcell]         # the RTL bench (cocotb, Icarus)
```

`src/ringosc_core.v` is the design; `src/cells_7t.v` and `src/cells_cmos5l.v` are the eight
cell wrappers it is written against, one file per library, the library cell instantiated and
kept; `src/tt_um_pettit_ringosc_7t.v` and `src/tt_um_pettit_ringosc.v` are the two tops.
`harden/configure.py` writes the LibreLane configuration for the library `SCL` names: the
7T build on the micro template rebuilt with 21 CoreSite7T rows and its Metal3 power straps
at the template's heights (the container's gate checks them), the PDK build on the shuttle's
own template. Nothing in a ring may be resized or buffered (`RSZ_DONT_TOUCH_RX` on the
`ro_*` names); the enable nets and the divider may. The flow, the overlay and the GitHub
workflow that hardens on the runner are those of the microcpu-7t repository; HARDEN.md is
the log.

In simulation (`test/`, `SIM_RING`) the wrappers are behavioural gates with made-up delays
in the right proportions, so every ring has a known period and the bench checks each ring's
stage count, the enable decode, the divider's taps, a reset in mid-run and a change of
selection while running. At gate level the library's models have no delays and an enabled
ring would never settle, so only the selections that enable no ring are driven.

## Measuring it

`host/ringosc_host.py` is the host side, in MicroPython for the demo board's RP2: `Ring(tt)`
puts a selection on `ui_in`, releases the reset, gives the two clocks the gate waits for and
counts the rising edges of `uo_out[0]` with a PIO state machine over a window timed by the
RP2 (200 ms by default; the ring's frequency is the count over the window times the
divider's ratio). `Ring(tt, slot=N)` drives the generic micro container's slot select on
`uio_in[1:0]` as well. `sweep()` measures the 17 rings, `divider()` reads the four taps and
`uo_out[1]` on a slow ring, `selftest(hz)` counts the RP2's own project clock, which checks
the counter and the window with no chip at all. The analysis is plain Python: `report()`
prints each ring's period and frequency, the delay per stage of every cell from its two
lengths, the line through the ladder's rungs and, where the shorter rungs leave it, the
frequency the divider's first flop follows and the one it does not (the count halves when
the flop catches every other edge, goes erratic, or stops).

`host/ringosc_run.py` runs it from a computer through mpremote and writes the frequencies
as JSON (`--out`; `--analyse FILE` reports on a saved file). `host/test_analysis.py` checks
the analysis on made-up tiles with a known flop limit and noise.

    python3 host/ringosc_run.py --project tt_um_pettit_ringosc_7t --divider --out ro7t.json
    python3 host/ringosc_run.py --project <the micro container> --slot 2 --out ro.json

Until there is silicon none of it has met a chip: `selftest` on any demo board checks the
counter, `test_analysis.py` the arithmetic.
