#!/usr/bin/env python3
"""configure.py [--overlay=FILE] [--out=FILE] - the LibreLane configuration for a local harden of the
ring oscillator micro tile in the cell library SCL names (the environment; the Makefile
exports it): ../src/config.json, then the tile's die, floorplan template and power grid
(tt-support-tools tech.py's IHPCmos5lTech configuration, copied below), then the library's
own variant (the top, the sources, its checker settings and density), then the overlay
(one trial's change), last wins. Writes config_merged.json, or --out.

  SCL=sg13cmos5l7t        tt_um_pettit_ringosc_7t on Michael Bell's seven-track library: the
                          floorplan template rebuilt on CoreSite7T rows (def_template_7t.py),
                          the Metal3 power straps kept at the template's heights
  SCL=sg13cmos5l_stdcell  tt_um_pettit_ringosc on the PDK's cells, the shuttle's own template
"""
import json
import os
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import def_template_7t  # noqa: E402

ROOT = os.path.dirname(HERE)
SCL = os.environ.get("SCL", "sg13cmos5l7t")
# tt-support-tools tech/ihp-sg13cmos5l/tile_sizes.yaml
TILE_SIZES = {"micro": [0, 0, 86.40, 68.04], "1x1": [0, 0, 202.08, 154.98]}
# IHPCmos5lTech.micro_librelane_config (tt-support-tools a329b99): the micro tile routes up
# to Metal3; its horizontal Metal3 stripes are its power pins, crossed by the container's
# Metal4 stripes. One pair of Metal2 stripes at each end of the core ties the Metal1 rails
# together; no standard cell can be placed under them.
MICRO = {
    "RT_MAX_LAYER": "Metal3",
    "PDN_MULTILAYER": True,
    "PDN_VERTICAL_LAYER": "Metal2",
    "PDN_VWIDTH": 1.2,
    "PDN_VSPACING": 0.72,
    "PDN_VPITCH": 76.8,
    "PDN_VOFFSET": 0.96,
    "PDN_HORIZONTAL_LAYER": "Metal3",
    "PDN_HWIDTH": 1.2,
    "PDN_HSPACING": 13.92,
    "PDN_HPITCH": 30.24,
    "PDN_HOFFSET": 7.56,
}
VARIANTS = {
    "sg13cmos5l7t": {
        "top": "tt_um_pettit_ringosc_7t",
        "sources": ["cells_7t.v", "ringosc_core.v", "tt_um_pettit_ringosc_7t.v"],
        "rows_7t": True,
        "config": {
            # the library's README: the power nets by these names, KLayout's stream-in
            # resolving cell name conflicts in favour of the library's GDS, Magic extracting
            # and checking the GDS (the LEF abstracts' Metal1 pins fail M1.d by the thousand)
            "VDD_NETS": ["VPWR"],
            "GND_NETS": ["VGND"],
            "KLAYOUT_CONFLICT_RESOLUTION": "OverwriteCell",
            "MAGIC_EXT_USE_GDS": True,
            "MAGIC_DRC_USE_GDS": True,
            # a hold fix is a buf_1, not the 8.5 um2 delaybuf (nothing to fix here: no clock)
            "EXTRA_EXCLUDED_CELLS": ["sg13cmos5l7t_delaybuf_1"],
            # the resizer repairs slews at the typical corner only and the 7T cells' slews
            # grow by a third to the slow corner (the glyph-7t and microcpu-7t runs)
            "DESIGN_REPAIR_MAX_SLEW_PCT": 35,
            # a clock tree for seven flops: small buffers (microcpu-7t), no double-spacing
            # rule on the trunk (it fenced off Metal2 on that tile)
            "CTS_SINK_CLUSTERING_SIZE": 64,
            "CTS_SINK_CLUSTERING_MAX_DIAMETER": 120,
            "CTS_ROOT_BUFFER": "sg13cmos5l7t_buf_4",
            "CTS_CLK_BUFFERS": ["sg13cmos5l7t_buf_2", "sg13cmos5l7t_buf_4"],
            "CTS_APPLY_NDR": "none",
            # the rings are about half the 21-row core
            "PL_TARGET_DENSITY_PCT": 65,
        },
    },
    "sg13cmos5l_stdcell": {
        "top": "tt_um_pettit_ringosc",
        "sources": ["cells_cmos5l.v", "ringosc_core.v", "tt_um_pettit_ringosc.v"],
        "rows_7t": False,
        "config": {
            # the same rings in the PDK's larger cells: about three quarters of the 16 rows
            "PL_TARGET_DENSITY_PCT": 80,
        },
    },
}


def load_json(path):
    with open(path, encoding="utf8") as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith("//")}


def main():
    if SCL not in VARIANTS:
        raise SystemExit("SCL=%s: one of %s" % (SCL, ", ".join(VARIANTS)))
    variant = VARIANTS[SCL]
    info = yaml.safe_load(open(os.path.join(ROOT, "info.yaml")))["project"]
    tiles = info["tiles"]
    cfg = load_json(os.path.join(ROOT, "src", "config.json"))
    for k, v in cfg.items():
        if isinstance(v, str) and v.startswith("dir::"):
            cfg[k] = "dir::../src/" + v[5:]
    template = "tt_block_%s_pgvdd%s.def" % (tiles, "_7t" if variant["rows_7t"] else "")
    cfg.update({
        "DESIGN_NAME": variant["top"],
        "VERILOG_FILES": ["dir::../src/" + s for s in variant["sources"]],
        "DIE_AREA": TILE_SIZES[tiles],
        "FP_DEF_TEMPLATE": "dir::" + template,
        "VDD_PIN": "VPWR",
        "GND_PIN": "VGND",
        "RT_MAX_LAYER": "Metal4",
    })
    rows = sites = None
    if tiles == "micro":
        cfg.update(MICRO)
        if variant["rows_7t"]:
            # The container's gate (micro_container.py check_micro_tile) and its power vias
            # want the Metal3 straps exactly where the template has them: 11.34 um from the
            # die bottom and every 15.12 after (PDN_HOFFSET 7.56 above a core that starts
            # one 3.78 um row up). The seven-track core starts one 2.94 um row up, so the
            # offset grows by the difference (microcpu-7t's t2 sat 0.84 um low: refused).
            cfg["PDN_HOFFSET"] = round(MICRO["PDN_HOFFSET"] + 3.78 - 2.94, 2)
            rows, sites = def_template_7t.write(os.path.join(HERE, "tt_block_%s_pgvdd.def" % tiles),
                                                os.path.join(HERE, template))
    cfg.update(variant["config"])
    overlay = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--overlay=")), None)
    if overlay:
        cfg.update(load_json(overlay))
    for k in [k for k in cfg if k.startswith("FP_PDN_") and k[3:] in cfg]:
        del cfg[k]
    # the template writes its booleans as 0 / 1
    BOOL_PREFIXES = ("RUN_", "ERROR_ON_", "LINTER_INCLUDE", "DESIGN_REPAIR_BUFFER", "MAGIC_DEF", "MAGIC_WRITE")
    BOOL_KEYS = ("GRT_ALLOW_CONGESTION", "FP_PDN_MULTILAYER", "PDN_MULTILAYER")
    for k, v in list(cfg.items()):
        if type(v) is int and v in (0, 1) and (k.startswith(BOOL_PREFIXES) or k in BOOL_KEYS):
            cfg[k] = bool(v)
    out = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--out=")), "config_merged.json")
    out = os.path.join(HERE, out)
    with open(out, "w", encoding="utf8") as f:
        json.dump(cfg, f, indent=2)
    print("%s: %s on %s, %s tile%s%s" % (
        out, variant["top"], SCL, tiles,
        " (%d rows of %d CoreSite7T sites)" % (rows, sites) if rows else "",
        ", overlay %s" % overlay if overlay else ""))


if __name__ == "__main__":
    main()
