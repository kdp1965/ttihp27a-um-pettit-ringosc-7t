`default_nettype none
`ifdef SIM_RING
`timescale 1ns / 1ps
`endif
// The cells the rings and the divider are built from, as instances of Michael Bell's sg13cmos5l7t seven-track library:
// the smallest drive of each (the library's _0 where it has one, the PDK's _1 is its smallest). The design is written against these
// nine wrappers so the same ringosc_core.v hardens on either library (cells_7t.v and
// cells_cmos5l.v; the Makefiles pick one). Without SIM_RING each wrapper is the library
// cell itself, marked keep so that synthesis leaves the rings exactly as drawn (nothing
// merged, nothing removed for having no load); with SIM_RING (the RTL bench) each is a
// behavioural gate with a made-up delay in ns, in the right proportions, so a simulated
// ring has a period test/test.py can predict and check the wiring with.
// (The models' power pins are left open: PINMISSING is a lint warning here.)
/* verilator lint_off PINMISSING */

module ro_inv (input wire a, output wire y);
`ifdef SIM_RING
  assign #0.10 y = ~a;
`else
  (* keep *) sg13cmos5l7t_inv_1 u (.A(a), .Y(y));
`endif
endmodule

// The buffer that hands a ring's constant inputs to eight stages at a time (and, through
// ro_inv, their complement), so no net inside a ring has a fanout the resizer would want
// to split: everything named ro_* is don't-touch, and a buffer the resizer cannot insert
// stops the flow.
module ro_buf (input wire a, output wire y);
`ifdef SIM_RING
  assign #0.10 y = a;
`else
  (* keep *) sg13cmos5l7t_buf_1 u (.A(a), .Y(y));
`endif
endmodule

module ro_nand2 (input wire a, input wire b, output wire y);
`ifdef SIM_RING
  assign #0.12 y = ~(a & b);
`else
  (* keep *) sg13cmos5l7t_nand2_0 u (.A(a), .B(b), .Y(y));
`endif
endmodule

module ro_nor2 (input wire a, input wire b, output wire y);
`ifdef SIM_RING
  assign #0.14 y = ~(a | b);
`else
  (* keep *) sg13cmos5l7t_nor2_0 u (.A(a), .B(b), .Y(y));
`endif
endmodule

module ro_a21oi (input wire a1, input wire a2, input wire b1, output wire y);
`ifdef SIM_RING
  assign #0.16 y = ~((a1 & a2) | b1);
`else
  (* keep *) sg13cmos5l7t_a21oi_0 u (.A1(a1), .A2(a2), .B1(b1), .Y(y));
`endif
endmodule

module ro_o21ai (input wire a1, input wire a2, input wire b1, output wire y);
`ifdef SIM_RING
  assign #0.16 y = ~((a1 | a2) & b1);
`else
  (* keep *) sg13cmos5l7t_o21ai_0 u (.A1(a1), .A2(a2), .B1(b1), .Y(y));
`endif
endmodule

module ro_mux2 (input wire a0, input wire a1, input wire s, output wire y);
`ifdef SIM_RING
  assign #0.22 y = s ? a1 : a0;
`else
  (* keep *) sg13cmos5l7t_mux2_1 u (.A0(a0), .A1(a1), .S(s), .Y(y));
`endif
endmodule

module ro_xor2 (input wire a, input wire b, output wire y);
`ifdef SIM_RING
  assign #0.24 y = a ^ b;
`else
  (* keep *) sg13cmos5l7t_xor2_1 u (.A(a), .B(b), .Y(y));
`endif
endmodule

// A rising-edge flop with an asynchronous active-low clear, for the divider: its first
// stage toggles at the ring's own frequency, which makes it the library's flop test.
module ro_dff (input wire d, input wire clk, input wire rst_b, output wire q);
`ifdef SIM_RING
  reg r;
  always @(posedge clk or negedge rst_b)
    if (!rst_b) r <= 1'b0;
    else r <= d;
  assign #0.30 q = r;
`else
  (* keep *) sg13cmos5l7t_dfrtp_1 u (.D(d), .CLK(clk), .RESET_B(rst_b), .Q(q));
`endif
endmodule
