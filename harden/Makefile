# Harden the ring oscillator micro tile on IHP sg13cmos5l, on this machine with LibreLane,
# in either cell library:
#
#   make pdk                      ../pdk: the ciel PDK by symlinks + the 7T library from ../lib (tools/pdk_overlay.py)
#   make harden TAG=t1            tt_um_pettit_ringosc_7t on Michael Bell's sg13cmos5l7t (the default SCL)
#   make harden TAG=s1 SCL=sg13cmos5l_stdcell      tt_um_pettit_ringosc on the PDK's cells
#   make synth TAG=x [SCL=...]    synthesis only: runs/x/*-yosys-synthesis/reports/stat.rpt
#   make status RUN=runs/t1 ; make clean
#   make precheck RUN=runs/t1 [SCL=...]    the shuttle's precheck on a run's GDS (needs ../tt)
#   make gl RUN=runs/t1 [SCL=...]          the gate-level bench on the run's netlist with the library's models
#   make gate RUN=runs/t1 [SCL=...]        the micro container's gate (check_micro_tile) on the run's LEF/GDS
#
# configure.py writes config_merged.json for the SCL (the top, the sources, the library's own
# settings, the floorplan template on the library's rows); every other target is the
# ttihp27a-um-pettit-microcpu-7t harden's. LibreLane and the tools come from the dev shell
# of a LibreLane checkout (LIBRELANE, 3.1.0rc1); the PDK is the one ciel installed under
# PDK_ROOT, read through the overlay with --manual-pdk. Results: runs/<tag>/final/.
LIBRELANE ?= $(HOME)/projects/tiny_tapeout/librelane-3.1.0rc1
export PDK_ROOT ?= $(HOME)/projects/fossi
PDK = ihp-sg13cmos5l
export SCL ?= sg13cmos5l7t
OVERLAY_PDK = $(abspath ../pdk)
TOP = $(if $(filter sg13cmos5l7t,$(SCL)),tt_um_pettit_ringosc_7t,tt_um_pettit_ringosc)
PYTHON ?= python3
TAG ?= $(shell date +%Y%m%d-%H%M%S)
TO ?=
OVERLAY ?=
CONF = $(if $(OVERLAY),--overlay=$(OVERLAY),)
FLOW = librelane --manual-pdk --pdk-root $(OVERLAY_PDK) --pdk $(PDK) --scl $(SCL) --hide-progress-bar --run-tag $(TAG)

ifeq ($(IN_NIX_SHELL),)
NIX_RUN = nix-shell $(LIBRELANE)/shell.nix --run
else
NIX_RUN = sh -c
endif

# The overlay the flows read; built when missing (make pdk rebuilds it after a change in ../lib)
OVERLAY_OK = $(OVERLAY_PDK)/$(PDK)/libs.tech/librelane/sg13cmos5l7t/config.tcl

pdk:
	$(PYTHON) ../tools/pdk_overlay.py --pdk-root $(PDK_ROOT)

$(OVERLAY_OK):
	$(MAKE) pdk

# One configuration file per run, so the two libraries' hardens can run side by side
CONFIG = config_$(TAG).json

harden: $(OVERLAY_OK)
	$(NIX_RUN) "python3 configure.py $(CONF) --out=$(CONFIG) && $(FLOW) $(if $(TO),--to $(TO),) $(CONFIG)" 2>&1 | tee harden-$(TAG).log

synth: $(OVERLAY_OK)
	$(NIX_RUN) "python3 configure.py $(CONF) --out=$(CONFIG) && $(FLOW) --to Yosys.Synthesis $(CONFIG)" 2>&1 | tee harden-$(TAG).log

RUN ?=
status:
	python3 status.py $(RUN)

clean:
	rm -rf runs config_*.json tt_block_micro_pgvdd_7t.def precheck_tmp chk

.PHONY: pdk harden synth status clean

# The shuttle's precheck on a run's GDS, from a submission-shaped copy (info.yaml with the
# run's top).  Needs ../tt (a checkout of tt-support-tools main with micro tile support) and
# TT_VENV (a venv with the tools' requirements); the PDK it checks against is ciel's.
TT_VENV ?= $(HOME)/projects/tiny_tapeout/ttihp27a/ttihp27a-um-pettit-flying-prisms/.venv-tt
TT_PDK_ROOT = $(or $(shell ls -d $(PDK_ROOT)/ciel/ihp-sg13/versions/*/ 2>/dev/null | head -1),$(PDK_ROOT))
TT_ENV = export PDK_ROOT=$(TT_PDK_ROOT) PDK=$(PDK) PATH=\$$PATH:$(TT_VENV)/bin;

PRECHECK_DIR = $(abspath precheck_tmp)
precheck:
	@test -f $(RUN)/final/gds/$(TOP).gds || (echo "no final GDS for $(TOP) in '$(RUN)'"; exit 1)
	rm -rf $(PRECHECK_DIR) && mkdir -p $(PRECHECK_DIR)/gds $(PRECHECK_DIR)/lef
	cp $(RUN)/final/gds/$(TOP).gds $(PRECHECK_DIR)/gds/ && cp $(RUN)/final/lef/$(TOP).lef $(PRECHECK_DIR)/lef/
	cp $(RUN)/final/pnl/$(TOP).pnl.v $(PRECHECK_DIR)/gds/$(TOP).v
	sed 's/^\(  top_module: *\).*/\1"$(TOP)"/' ../info.yaml > $(PRECHECK_DIR)/info.yaml
	cd ../tt/precheck && $(NIX_RUN) "$(TT_ENV) $(TT_VENV)/bin/python precheck.py --gds $(PRECHECK_DIR)/gds/$(TOP).gds --tech $(PDK)" 2>&1 | tee $(CURDIR)/precheck-$(notdir $(RUN)).log

# The gate-level bench (../test, cocotb from COCOTB) on a run's netlist with the library's
# Verilog models (the overlay's PDK_ROOT)
COCOTB ?= $(HOME)/venvs/cocotb/bin
gl:
	cp $(RUN)/final/nl/$(TOP).nl.v ../test/gate_level_netlist.v
	cd ../test && PATH=$(COCOTB):$$PATH PDK_ROOT=$(OVERLAY_PDK) PDK=$(PDK) SCL=$(SCL) TOP=$(TOP) GATES=yes $(MAKE) -B

# The micro container's gate on a run: pins and power stripes on the template, as the
# shuttle checks every micro tile (tt-support-tools micro_container.py)
gate:
	rm -rf chk && mkdir chk && cp $(RUN)/final/gds/$(TOP).gds $(RUN)/final/lef/$(TOP).lef chk/
	GIT_PYTHON_REFRESH=quiet GIT_PYTHON_GIT_EXECUTABLE=/opt/homebrew/bin/git PDK_ROOT=$(TT_PDK_ROOT) $(TT_VENV)/bin/python -c 'import sys; sys.path.insert(0, "../tt"); import micro_container as m; e = m.check_micro_tile("$(PDK)", "chk", "$(TOP)"); print("check_micro_tile $(TOP):", e or "OK"); sys.exit(1 if e else 0)'

.PHONY: precheck gl gate
