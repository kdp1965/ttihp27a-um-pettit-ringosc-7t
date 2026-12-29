"""The micro tile's DEF template for the seven-track rows.

Tiny Tapeout's template (tt_block_micro_pgvdd.def) supplies the die area and the
pins, and LibreLane builds the rows itself from PLACE_SITE, but the template's own
ROW statements name the PDK's CoreSite, which is not in the sg13cmos5l7t LEF, and
the DEF parser refuses the file. This writes a copy with the rows rebuilt on
CoreSite7T (0.48 x 2.94 um, the same margins: one row height top and bottom, six
sites left and right): 21 rows of 168 sites where the PDK's cells have 16.
configure.py runs it for every configuration.

    python3 def_template_7t.py tt_block_micro_pgvdd.def tt_block_micro_pgvdd_7t.def
"""
import re
import sys

SITE = "CoreSite7T"
SITE_W, SITE_H = 480, 2940  # DEF units (nm)


def rebuild_rows(def_text):
    die = re.search(r"^DIEAREA \( (\d+) (\d+) \) \( (\d+) (\d+) \) ;", def_text, re.M)
    x0, y0, x1, y1 = map(int, die.groups())
    old = re.findall(r"^ROW (\S+) (\S+) (\d+) (\d+) (\S+) DO (\d+) BY 1 STEP (\d+) 0 ;\s*$", def_text, re.M)
    if not old:
        raise SystemExit("no ROW statements in the template")
    row_x = int(old[0][2])
    sites = int(old[0][5])
    step = int(old[0][6])
    assert step == SITE_W, f"site width {step} in the template, {SITE_W} expected"
    y = y0 + SITE_H
    rows = []
    n = 0
    while y + SITE_H <= y1 - SITE_H:
        orient = "N" if n % 2 == 0 else "FS"
        rows.append(f"ROW ROW_{n} {SITE} {row_x} {y} {orient} DO {sites} BY 1 STEP {SITE_W} 0 ;")
        y += SITE_H
        n += 1
    text = re.sub(r"^ROW .*\n", "", def_text, flags=re.M)
    text = re.sub(r"^(TRACKS )", "\n".join(rows) + "\n\\1", text, count=1, flags=re.M)
    return text, n, sites


def write(template, out):
    text, n, sites = rebuild_rows(open(template).read())
    open(out, "w").write(text)
    return n, sites


if __name__ == "__main__":
    n, sites = write(sys.argv[1], sys.argv[2])
    print(f"{sys.argv[2]}: {n} rows of {sites} {SITE} sites")
