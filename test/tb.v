`default_nettype none
`timescale 1ns / 1ps

/* This testbench just instantiates the module and makes some convenient wires
   that can be driven / tested by the cocotb test.py.
*/
`ifndef TOP
`define TOP tt_um_pettit_ringosc_7t
`endif

module tb ();

  // Dump the signals to a FST file. You can view it with gtkwave or surfer.
  initial begin
    $dumpfile("tb.fst");
    $dumpvars(0, tb);
    #1;
  end

  // Wire up the inputs and outputs:
  reg clk;
  reg rst_n;
  reg [7:0] ui_in;
  wire [7:0] uo_out;

  // A micro tile has only clk, rst_n, ui_in and uo_out.  The IHP gate-level
  // netlist (final/nl) has no power pins, so nothing is added under GL_TEST.
  // TOP is the build's top (the Makefile: tt_um_pettit_ringosc_7t or tt_um_pettit_ringosc).
  `TOP user_project (
      .ui_in  (ui_in),    // Dedicated inputs
      .uo_out (uo_out),   // Dedicated outputs
      .clk    (clk),      // clock
      .rst_n  (rst_n)     // not reset
  );

endmodule
