## How it works

Seventeen ring oscillators, each a chain of inverting stages of one standard cell closed
through a nand2 gate, built from Michael Bell's seven-track cell library for IHP sg13cmos5l
(sg13cmos5l7t): an inverter ladder of 2 to 12 stages, an 8-stage inverter ring with every
stage loaded to fanout 4, and nand2, nor2, a21oi, o21ai and mux2 rings of 8 and 16 stages.
`ui_in` selects one; it runs while `rst_n` is high, the others sit still, and a twelve-stage
ripple divider built from the library's own flops brings it down to a frequency the pins and
the host can count. The period of a ring is 2 (N d + o): two lengths of one cell give its
delay d with the gate's overhead o cancelled, the ladder gives the inverter's delay from a
straight line, and where the short rungs leave that line the divider's first flop, which
toggles at the ring's own frequency, has stopped following: the flop's speed.

The same design built from the PDK's own cells (`tt_um_pettit_ringosc`, in the same
repository) is meant to sit beside this one in a micro-tile container, for the comparison
of the two libraries in one piece of silicon.

## How to test

Hold `rst_n` low, set `ui_in[2:0]` to the ring (0 the ladder, 1 the FO4 inverters, 2 nand2,
3 nor2, 4 a21oi, 5 o21ai, 6 mux2), `ui_in[5:3]` to the length (ladder: 2 (LEN + 1)
inverters, LEN 0 to 5; the others: 0 for 8 stages, 1 for 16; the FO4 ring has LEN 0 only)
and `ui_in[7:6]` to the divider (0: 64, 1: 256, 2: 1024, 3: 4096), with the clock running at
any frequency. Release `rst_n`: two clocks later the ring starts, and `uo_out[0]` toggles at
the ring's frequency divided by the ratio chosen; `uo_out[1]` is the ring divided by 4096.
Count the edges over a timed window (the RP2040's PWM input counter or a PIO program, or a
logic analyzer), multiply by the ratio, and that is the ring. `uo_out[7:2]` echo
`ui_in[7:2]`. A selection with no ring behind it (RING 7, the FO4 ring at LEN other than 0,
LEN 2 to 7 of the others, LEN 6 and 7 of the ladder) leaves the outputs at 0.

Measure the two lengths of a kind and take (T16 - T8) / 16 for the cell's delay; sweep the
ladder for the inverter's and for the frequency at which the counts stop scaling with the
length.

The repository's `host/ringosc_run.py` does all of it through the demo board: it copies
`host/ringosc_host.py` to the RP2, counts each ring's edges with a PIO state machine over a
timed window, checks the counter against the RP2's own clock first, and prints every
ring's period, the delay per stage of each cell, the line through the ladder's rungs and
the rung at which the divider's first flop stops following.

## External hardware

None.
