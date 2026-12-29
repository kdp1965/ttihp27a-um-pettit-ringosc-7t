# Makefile
# See https://docs.cocotb.org/en/stable/quickstart.html for more info

# defaults
SIM ?= icarus
FST ?= -fst # Use more efficient FST format
TOPLEVEL_LANG ?= verilog
SRC_DIR = $(PWD)/../src

# The cell library decides the top and the wrapper file (the tops differ in name only):
#   SCL=sg13cmos5l7t        tt_um_pettit_ringosc_7t, cells_7t.v      (the default)
#   SCL=sg13cmos5l_stdcell  tt_um_pettit_ringosc,    cells_cmos5l.v
SCL ?= sg13cmos5l7t
ifeq ($(SCL),sg13cmos5l7t)
TOP ?= tt_um_pettit_ringosc_7t
CELLS ?= cells_7t.v
else
TOP ?= tt_um_pettit_ringosc
CELLS ?= cells_cmos5l.v
endif
PROJECT_SOURCES = $(CELLS) ringosc_core.v $(TOP).v
COMPILE_ARGS += -DTOP=$(TOP)

ifneq ($(GATES),yes)

# RTL simulation: SIM_RING makes the cell wrappers behavioural gates with delays, so the
# rings oscillate (a ring of zero-delay cells would stall the simulator)
SIM_BUILD				= sim_build/rtl
COMPILE_ARGS    += -DSIM_RING
VERILOG_SOURCES += $(addprefix $(SRC_DIR)/,$(PROJECT_SOURCES))

else

# Gate level simulation: the netlist on the library's zero-delay models. The bench keeps
# every ring off (test.py: GATES), since a zero-delay ring never settles.
SIM_BUILD				= sim_build/gl
COMPILE_ARGS    += -DGL_TEST
COMPILE_ARGS    += -DFUNCTIONAL
COMPILE_ARGS    += -DSIM
# Cell models: the I/O cells of the PDK in $(PDK) and the standard cell library $(SCL)
# (sg13cmos5l7t in the pdk/ overlay: make -C harden pdk, PDK_ROOT = that overlay; the
# PDK's own library is sg13cmos5l_stdcell)
PDK ?= ihp-sg13cmos5l
PDK_CELL_PREFIX = $(patsubst ihp-%,%,$(PDK))
PDK_LIBS_REF = $(PDK_ROOT)/$(PDK)/libs.ref
VERILOG_SOURCES += $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_io/verilog/$(PDK_CELL_PREFIX)_io.v
VERILOG_SOURCES += $(wildcard $(PDK_LIBS_REF)/$(SCL)/verilog/*_udp.v)
VERILOG_SOURCES += $(PDK_LIBS_REF)/$(SCL)/verilog/$(SCL).v

# this gets copied in by the GDS action workflow
VERILOG_SOURCES += $(PWD)/gate_level_netlist.v

endif

# Allow sharing configuration between design and testbench via `include`:
COMPILE_ARGS 		+= -I$(SRC_DIR)

# Include the testbench sources:
VERILOG_SOURCES += $(PWD)/tb.v
TOPLEVEL = tb

# List test modules to run, separated by commas and without the .py suffix:
COCOTB_TEST_MODULES = test

# include cocotb's make rules to take care of the simulator setup
include $(shell cocotb-config --makefiles)/Makefile.sim
