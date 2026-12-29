`default_nettype none
`ifdef SIM_RING
`timescale 1ns / 1ps
`endif
/*
 * ringosc_core - ring oscillators of a cell library, one at a time, divided down to a pin.
 *
 * Seventeen rings, each a chain of inverting stages of one cell closed through a nand2
 * enable gate (the gate counts as one inversion; every chain has an even number of stages,
 * so the loop inverts). The host selects one with ui_in and holds rst_n high; the selected
 * ring runs, the others sit still, and a 12-stage ripple divider built from the library's
 * own flops brings the ring down to a frequency the pins and the host can count:
 *
 *   ui_in[2:0]  RING  0: the ladder, 2 .. 12 inverters (LEN = 0 .. 5: 2*(LEN+1) stages)
 *                     1: 8 inverters, each stage loaded with three more inverter inputs
 *                        (FO4; LEN 0 only: its FO1 twin is the ladder's 8)
 *                     2: nand2  3: nor2  4: a21oi  5: o21ai  6: mux2 (the select path)
 *                     7: none
 *   ui_in[5:3]  LEN   for RING 2..6: 0 = 8 stages, 1 = 16 stages
 *                     a RING/LEN with no ring behind it leaves the divider at 0
 *   ui_in[7:6]  DIV   uo_out[0] = the ring divided by 64, 256, 1024 or 4096
 *   uo_out[0]   the ring divided by DIV
 *   uo_out[1]   the ring divided by 4096
 *   uo_out[7:2] ui_in[7:2], echoed
 *   rst_n       low: every ring off, the divider cleared; high: the selected ring runs
 *   clk         times the start of a ring (two clocks after reset or a new selection); any
 *               frequency
 *
 * What it measures. The period of a ring is 2 * (N * d + o): N stages of delay d and the
 * gate's own delay o with whatever the output loading adds, the same for every ring of a
 * kind. Two lengths of one kind give d = (T16 - T8) / 16 with o cancelled; the ladder's
 * eight lengths give the inverter's d from a straight line and show, where the measured
 * points leave that line, the frequency at which the divider's first flop can no longer
 * toggle. The constant inputs the cells need (the nand2's other input high, the nor2's low,
 * the a21oi's A2 high and B1 low, ...) come from the ring's own selection, so no tie cell
 * is in a ring and a ring that is off is a chain of constants. They are set as soon as
 * ui_in selects the ring; the gate opens a clock or two later, when the selection has been
 * stable for a full clock (sel_q, stable_q). Started together, the constants and the gate
 * would flip every stage at once and the ring could run for a while in the mode where all
 * stages toggle in step (the RTL bench, with ideal delays, stays in it for ever); started
 * through the gate alone, a single edge goes round.
 *
 * Synthesis must not touch the rings: the cells are instantiated (cells_*.v, keep) and
 * everything named ro_* is don't-touch for the resizer (RSZ_DONT_TOUCH_RX). A net the
 * resizer may not buffer must never need it, so the constants reach the stages through
 * kept buffers of eight loads each; the selection logic outside the rings is ordinary.
 */

/* verilator lint_off UNOPTFLAT */
module ro_ring #(
    parameter KIND = 0,  // 0 inverter, 1 inverter FO4, 2 nand2, 3 nor2, 4 a21oi, 5 o21ai, 6 mux2, 7 xor2
    parameter N = 8      // stages, even
) (
    input  wire gate,    // closes the loop
    input  wire en,      // the stages' constant inputs: set before the gate opens
    output wire out      // the gate's output: the ring's signal, or 1 when off
);
  wire [N:0] ro_n;       // ro_n[0] the gate's output, ro_n[i+1] stage i's

  ro_nand2 ro_gate (.a(gate), .b(ro_n[N]), .y(ro_n[0]));

  // The constant inputs, en and its complement, reach the stages through one kept buffer
  // (inverter) per eight stages, so that no ring net has a fanout above the library's
  // limit: every ro_* net and cell is don't-touch for the resizer, which could neither
  // split such a net nor stop at the error.
  localparam G = (N + 7) / 8;
  wire [G-1:0] ro_en, ro_nen;
  genvar g;
  generate
    for (g = 0; g < G; g = g + 1) begin : grp
      if (KIND == 2 || KIND == 4 || KIND == 5 || KIND == 6 || KIND == 7) begin : hi
        ro_buf ro_eb (.a(en), .y(ro_en[g]));
      end else begin : nohi
        assign ro_en[g] = 1'b1;
      end
      if (KIND == 3 || KIND == 4 || KIND == 5 || KIND == 6) begin : lo
        ro_inv ro_ei (.a(en), .y(ro_nen[g]));
      end else begin : nolo
        assign ro_nen[g] = 1'b0;
      end
    end
  endgenerate

  genvar i;
  generate
    for (i = 0; i < N; i = i + 1) begin : st
      if (KIND == 0 || KIND == 1) begin : inv
        ro_inv ro_c (.a(ro_n[i]), .y(ro_n[i+1]));
      end
      if (KIND == 1) begin : fo4
        wire [2:0] ro_d;   // the dummy loads' outputs go nowhere (keep holds the cells)
        ro_inv ro_l0 (.a(ro_n[i+1]), .y(ro_d[0]));
        ro_inv ro_l1 (.a(ro_n[i+1]), .y(ro_d[1]));
        ro_inv ro_l2 (.a(ro_n[i+1]), .y(ro_d[2]));
      end
      if (KIND == 2) begin : nand2
        ro_nand2 ro_c (.a(ro_n[i]), .b(ro_en[i/8]), .y(ro_n[i+1]));
      end
      if (KIND == 3) begin : nor2
        ro_nor2 ro_c (.a(ro_n[i]), .b(ro_nen[i/8]), .y(ro_n[i+1]));
      end
      if (KIND == 4) begin : a21oi
        ro_a21oi ro_c (.a1(ro_n[i]), .a2(ro_en[i/8]), .b1(ro_nen[i/8]), .y(ro_n[i+1]));
      end
      if (KIND == 5) begin : o21ai
        ro_o21ai ro_c (.a1(ro_n[i]), .a2(ro_nen[i/8]), .b1(ro_en[i/8]), .y(ro_n[i+1]));
      end
      if (KIND == 6) begin : mux2
        ro_mux2 ro_c (.a0(ro_en[i/8]), .a1(ro_nen[i/8]), .s(ro_n[i]), .y(ro_n[i+1]));
      end
      if (KIND == 7) begin : xor2
        ro_xor2 ro_c (.a(ro_n[i]), .b(ro_en[i/8]), .y(ro_n[i+1]));
      end
      // KIND 7 is not built in ringosc_core (the PDK's xor2 rings cost more of the micro
      // tile than the comparison is worth); the stage is here for a later tile.
    end
  endgenerate

  assign out = ro_n[0];
endmodule
/* verilator lint_on UNOPTFLAT */


module ringosc_core (
    input  wire [7:0] ui_in,
    output wire [7:0] uo_out,
    input  wire       clk,
    input  wire       rst_n
);
  wire [5:0] sel  = ui_in[5:0];   // {LEN, RING}
  wire [2:0] ring = ui_in[2:0];
  wire [2:0] len  = ui_in[5:3];
  wire [1:0] dv   = ui_in[7:6];

  // The selection a clock ago, and whether it had already been the same for the clock
  // before: the gates open when the selection has stood a full clock, and close the
  // moment it changes or reset falls.
  reg [5:0] sel_q;
  reg       stable_q;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      sel_q    <= 6'd0;
      stable_q <= 1'b0;
    end else begin
      sel_q    <= sel;
      stable_q <= (sel == sel_q);
    end
  wire go = stable_q & (sel == sel_q);

  // RING 0: the ladder, 2, 4, ... 12 inverters
  wire [5:0] lad_o;
  genvar k;
  generate
    for (k = 0; k < 6; k = k + 1) begin : lad
      localparam [5:0] S = {k[2:0], 3'd0};
      wire gate = go & (sel_q == S);
      ro_ring #(.KIND(0), .N(2 * (k + 1))) r (.gate(gate), .en(1'b1), .out(lad_o[k]));
    end
  endgenerate

  // RING 1: 8 inverters at fanout 4
  wire fo4_o;
  wire fo4_gate = go & (sel_q == {3'd0, 3'd1});
  ro_ring #(.KIND(1), .N(8)) fo4 (.gate(fo4_gate), .en(1'b1), .out(fo4_o));

  // RING 2 .. 6: one kind each, 8 stages (LEN 0) and 16 (LEN 1)
  wire [6:2] t8_o, t16_o;
  generate
    for (k = 2; k < 7; k = k + 1) begin : typ
      localparam [2:0] K = k;
      wire en8     = rst_n & (ring == K) & (len == 3'd0);
      wire en16    = rst_n & (ring == K) & (len == 3'd1);
      wire gate8   = go & (sel_q == {3'd0, K});
      wire gate16  = go & (sel_q == {3'd1, K});
      ro_ring #(.KIND(k), .N(8))  r8  (.gate(gate8),  .en(en8),  .out(t8_o[k]));
      ro_ring #(.KIND(k), .N(16)) r16 (.gate(gate16), .en(en16), .out(t16_o[k]));
    end
  endgenerate

  // The running ring: the others' gates sit at 1
  wire osc = (&lad_o) & fo4_o & (&t8_o) & (&t16_o);

  // The divider: 12 toggle flops in a ripple chain, stage k clocked by the fall of stage
  // k-1, so q[5] has a period of 64 ring cycles, q[7] 256, q[9] 1024, q[11] 4096. The
  // first stage sees the ring itself.
  wire [11:0] q, nq;
  generate
    for (k = 0; k < 12; k = k + 1) begin : dvd
      ro_inv ni (.a(q[k]), .y(nq[k]));
      if (k == 0) begin : first
        ro_dff ff (.d(nq[0]), .clk(osc), .rst_b(rst_n), .q(q[0]));
      end else begin : next
        ro_dff ff (.d(nq[k]), .clk(nq[k-1]), .rst_b(rst_n), .q(q[k]));
      end
    end
  endgenerate

  assign uo_out[0]   = (dv == 2'd0) ? q[5] : (dv == 2'd1) ? q[7] : (dv == 2'd2) ? q[9] : q[11];
  assign uo_out[1]   = q[11];
  assign uo_out[7:2] = ui_in[7:2];
endmodule
