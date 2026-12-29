`default_nettype none
`ifdef SIM_RING
`timescale 1ns / 1ps
`endif
// The ring oscillator micro tile built from Michael Bell's sg13cmos5l7t seven-track cells (cells_7t.v):
// ringosc_core.v through that file's wrappers. The two tops exist so the two builds have
// different names in one container.
module tt_um_pettit_ringosc_7t (
    input  wire [7:0] ui_in,
    output wire [7:0] uo_out,
    input  wire       clk,
    input  wire       rst_n
);
  ringosc_core core (.ui_in(ui_in), .uo_out(uo_out), .clk(clk), .rst_n(rst_n));
endmodule
