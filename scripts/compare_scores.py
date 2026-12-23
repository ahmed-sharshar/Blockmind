#!/usr/bin/env python3
"""Compare reproduced score reports with the shipped reference reports, value by value.

  python scripts/compare_scores.py results/scores/reference results/scores/reproduced

Every JSON file under REFERENCE (scores.json, review_additions.json, agreement.json) is compared with the file of the
same relative path under REPRODUCED. Numbers must agree to a relative tolerance of 1e-9 (summation order can move the
last digit of a float); strings and the rest must be equal, except free-text fields that quote file locations.
Not compared: the variational-Bayes fit of the memory decay model (decay_model/mixed_glm_vb, walk_sd_log and its
warnings; statsmodels' fit_vb is not bit-reproducible between runs); the pooled logistic fit with walk-bootstrap
intervals beside it is compared. Prints a line per file and exits 1 if anything differs.
"""
import json
import math
import sys
from pathlib import Path

TOL = 1e-9
TEXT_FIELDS = ("sources", "notes", "note", "path", "paths", "runs", "created", "date", "generated")
NOT_REPRODUCIBLE = ("/decay_model/mixed_glm_vb", "/decay_model/walk_sd_log", "/decay_model/mixed_glm_warnings")


def flat(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from flat(v, f"{p}/{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from flat(v, f"{p}[{i}]")
    else:
        yield p, o


def same(a, b):
    if isinstance(a, bool) or isinstance(b, bool) or not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return a == b
    if math.isnan(a) and math.isnan(b):
        return True
    return math.isclose(a, b, rel_tol=TOL, abs_tol=TOL)


def text_field(path):
    return any(f"/{f}" in path for f in TEXT_FIELDS) or any(n in path for n in NOT_REPRODUCIBLE)


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    ref, rep = Path(sys.argv[1]), Path(sys.argv[2])
    bad = 0
    for f in sorted(ref.rglob("*.json")):
        g = rep / f.relative_to(ref)
        if not g.exists():
            print(f"MISSING  {g}")
            bad += 1
            continue
        a, b = dict(flat(json.loads(f.read_text()))), dict(flat(json.loads(g.read_text())))
        diff = [k for k in a if k in b and not same(a[k], b[k]) and not text_field(k)]
        missing = [k for k in a if k not in b and not text_field(k)]
        extra = [k for k in b if k not in a and not text_field(k)]
        ok = not (diff or missing or extra)
        bad += not ok
        print(f"{'OK      ' if ok else 'DIFFERS '} {f.relative_to(ref)}: {len(a)} values"
              + ("" if ok else f"; {len(diff)} different, {len(missing)} missing, {len(extra)} extra; e.g. "
                 f"{(diff or missing or extra)[:3]}"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
