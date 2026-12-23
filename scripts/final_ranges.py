#!/usr/bin/env python3
"""BLOCKMIND final protocol (2026-12-09): the sourced range table for all 107 catalogue entries.

Writes data/benchmark/catalogue_ranges.json (final_common.RANGES, schema final_common.RANGES_SCHEMA): per entry the
published range of volumetric heat capacity (density x specific heat), the solar-reflectance range (new to weathered) and
the porosity class of the bulk substrate under final_common.POROSITY_RULE, each with its sources.

  $PY scripts/final_ranges.py build     # write the JSON (+ ranges_sources/bibliography.json, evidence.tsv) and validate
  $PY scripts/final_ranges.py check     # validate the written JSON against the catalogue and this table (no writing)
  $PY scripts/final_ranges.py report    # counts: borderline entries; Stage 1 points / Stage 2 markers that are borderline

Method (docs/BENCHMARK.md has the full note):
  * Every number comes from an evidence item below: V(source, row, density, cp) or VD(source, row, value) for the
    thermal range, S(source, row, value) or SA(source, row, absorptance) for solar reflectance (SR = 1 - absorptance,
    opaque surfaces). Products are computed here, not typed by hand. A density or cp range in one source is used at
    both ends (corner products). Items marked use=False are recorded with the reason they are not used.
  * vhc_range = [min, max] over the used items, rounded outward to 0.001 MJ/(m3 K); sr_range likewise to 0.01.
  * Source "CAT" = a value the catalogue v2.7 cites; it is used where no open source was found and is labelled
    "not re-verified". Every other source was read in the open text named in BIB.
  * A catalogue value outside its range is allowed only with a FLAG line (the catalogue itself is never changed).
  * porosity_final starts from the catalogue's legacy_porosity_label and is changed only where that label rested on a
    coating, glaze, sealer, burnish or char layer, on an assembly, or on air (not liquid) porosity -- the review's rule
    (bulk substrate, coatings ignored). porosity_borderline = credible sources put the bulk material in two classes.
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import final_common as C  # noqa: E402

VERSION = "final-20261209-ranges-v1"
CREATED = "2026-12-09"
SRC_DIR = C.DATA / "ranges_sources"
S1_ANSWERS = C.S1_RING / "answers.jsonl"   # = the plain point set's answers
S2_FACTS = C.S2_RING / "oracle_facts.json"
S2_EPISODES = C.S2_RING / "episodes.json"

# ── bibliography ──────────────────────────────────────────────────────────────
BIB = {
    "ISO12524": "ISO 12524:2000 / EN 12524 tabulated design values (the tables carried into ISO 10456:2007 Table 3), as "
                "listed in Johra H. (2021) Thermal properties of building materials - Review and database, DCE Technical "
                "Report 289, Aalborg University, doi:10.54337/aau456230861, appendix dataset (source [4]). Ranged ISO "
                "rows appear there at their mid density.",
    "ANNEX14": "IEA EBC Annex 14 Catalogue of Material Properties (1991), as listed in Johra (2021) source [2].",
    "CSTB": "CSTB, French thermal regulation RT2012 material values, as listed in Johra (2021) source [10].",
    "FPL99": "Simpson W., TenWolde A. (1999) Physical properties and moisture relations of wood, USDA FPL Wood Handbook "
             "ch. 3, as listed in Johra (2021) source [9] (density = specific gravity x 1000, 12 % MC rows used).",
    "AAU": "Aalborg University laboratory measurements (25 C), as listed in Johra (2021) source [1].",
    "AAUREV": "Aalborg University internal review document (product data), as listed in Johra (2021) source [76].",
    "TEXT": "Stankovic S.B., Popovic D., Poparic G.B. (2008) Polymer Testing 27:41-48, textile fabrics, as listed in "
            "Johra (2021) source [5].",
    "EC2": "EN 1992-1-2:2004 Eurocode 2 Part 1-2 (structural fire design) concrete properties at ambient "
           "temperature, as listed in Johra (2021) source [38].",
    "LANGMANS": "Langmans J., Klein R., Roels S. (2012) Building and Environment 56:192-202, mineral wool, as listed in "
                "Johra (2021) source [72].",
    "INC": "Incropera-type property tables (UMD FireBid material database), as listed in Johra (2021) source [75].",
    "ASHRAE21-T1": "ASHRAE Handbook - Fundamentals 2021 (SI), ch. 26 'Heat, air and moisture control in building "
                   "assemblies - material properties', Table 1 'Building and insulating materials: design values' "
                   "(handbook.ashrae.org, read 2026-12-09). Woods are at 12 % MC; values at 24 C mean temperature.",
    "ASHRAE21-33": "ASHRAE Handbook - Fundamentals 2021 (SI), ch. 33 'Physical properties of materials', Table 3 "
                   "'Properties of solids' (and Table 2 for liquid water) (handbook.ashrae.org, read 2026-12-09).",
    "EPLUS-HOF05": "EnergyPlus dataset ASHRAE_2005_HOF_Materials.idf (NREL/EnergyPlus, GitHub develop branch): ASHRAE "
                   "HOF 2005 ch. 30 Table 19 and ch. 25 material values.",
    "EPLUS-GLASS": "EnergyPlus dataset WindowGlassMaterials.idf (NREL/EnergyPlus, GitHub develop branch): normal-"
                   "incidence front solar reflectance of glazing products.",
    "BR443": "BRE BR 443 Conventions for U-value calculations, 2019 edition: 'Gypsum plasterboard' (standard wallboard "
             "density up to 700 kg/m3; higher density up to 900 kg/m3) and the heat-capacity defaults (gypsum, plasters, "
             "renders, plasterboard cp 840; glass 750; timber 1600; plywood 1700 J/(kg K)).",
    "IESVE": "IES Virtual Environment 2021 help, Apache reference data 'Table 6 Thermal conductivity, specific heat "
             "capacity and density' and the glazing table (library compiled from CIBSE Guide A and DOE-2 data; row "
             "codes such as BK04 or HF-E1 are DOE-2 library codes).",
    "BEPAC": "Clarke J.A., Yaneske P.P., Pinney A.A. (1990) The harmonisation of thermal properties of building "
             "materials, BEPAC Research Report, BRE PD 109/90 (ESRU, University of Strathclyde): sec. 4.3-4.6 merged "
             "datasets (codes A ASHRAE, C CIBSE, D DOE-2, E ESP, T CSTC/NBN Belgium, S Netherlands, I India) and "
             "sec. 4.7 solar absorptivity.",
    "OKE87": "Oke T.R. (1987) Boundary Layer Climates, 2nd ed., tables of urban and natural surfaces, as reproduced in "
             "Spangmyr M. (2010) Lund University Seminar series 180, Table 2.1 (albedo), and in Maynooth University "
             "chapter 'The energy budget of the urban surface: two locations in Dublin', Table 1 (albedo, density, "
             "heat capacity; 'modified from Oke 1987').",
    "FPL10": "USDA Forest Products Laboratory (2010) Wood Handbook, FPL-GTR-190: ch. 2 species descriptions, Table 4-8 "
             "heat capacity of solid wood (12 % MC: 1.6 kJ/(kg K) at 17 C, 1.7 at 27 C; 5 % MC: 1.4), Eq. 4-9/4-11 "
             "(Stamm) for specific gravity at 12 % MC from basic specific gravity, Table 5-3b basic specific gravity.",
    "BB97": "Berdahl P., Bretz S. (1997) Preliminary survey of the solar reflectance of cool roofing materials, Energy "
            "and Buildings 25:149-158 (LBNL-41294 preprint, escholarship.org/uc/item/4r6526jf).",
    "RA79": "Reagan J.A., Acklam D.M. (1979) Energy and Buildings 2:237-248, measured albedos as abridged in Taha H., "
            "Sailor D., Akbari H. (1992) High-albedo materials for reducing building cooling energy use, LBL-31721, "
            "Table 9.",
    "LBL31721": "Taha H., Sailor D., Akbari H. (1992) High-albedo materials for reducing building cooling energy use, "
                "LBL-31721 (osti.gov 7000986): text values (Threlkeld: new concrete 0.33, old 0.22; measured corrugated "
                "metal roof albedo 0.17).",
    "WG66": "Wechsler A.E., Glaser P.E. (1966) as tabulated in Taha et al. (1992) LBL-31721 Table 11 (albedo); some rows "
            "of that table are inconsistent, only the rows quoted here are used.",
    "EPA08": "US EPA (2008) Reducing Urban Heat Islands: Compendium of Strategies, ch. 4 Cool Roofs (traditional clay or "
             "concrete tiles 10-30 %; ENERGY STAR steep-slope metal 20-90 %) and ch. 5 Cool Pavements (new asphalt about "
             "5 % rising to 15-20 % with age; conventional pavements 5-40 %).",
    "ETB": "Engineering ToolBox, 'Solar radiation absorbed by materials' (absorptance table). Last-resort source; used "
           "only beside another source.",
    "CAT": "BLOCKMIND material catalogue v2.7 (data/material_hierarchy.json): a value the catalogue cites from the "
           "named reference. Not re-verified in this audit (the reference was not openly available or not read).",
}

# ── evidence constructors ─────────────────────────────────────────────────────


def _pair(x):
    return (x, x) if isinstance(x, (int, float)) else (x[0], x[1])


def V(src, row, rho, cp, use=True, why=None):
    """density (kg/m3) x specific heat (J/(kg K)); a (lo, hi) tuple in either gives corner products."""
    r, c = _pair(rho), _pair(cp)
    return {"kind": "vhc", "src": src, "row": row, "rho": r, "cp": c,
            "lo": r[0] * c[0] / 1e6, "hi": r[1] * c[1] / 1e6, "use": use, "why": why}


def VD(src, row, lo, hi=None, use=True, why=None):
    """a volumetric heat capacity stated directly, MJ/(m3 K)."""
    return {"kind": "vhc", "src": src, "row": row, "rho": None, "cp": None, "lo": lo, "hi": lo if hi is None else hi,
            "use": use, "why": why}


def S(src, row, lo, hi=None, use=True, why=None):
    return {"kind": "sr", "src": src, "row": row, "absorptance": None, "lo": lo, "hi": lo if hi is None else hi,
            "use": use, "why": why}


def SA(src, row, a_lo, a_hi=None, use=True, why=None):
    """solar absorptance of an opaque surface: SR = 1 - absorptance."""
    a_hi = a_lo if a_hi is None else a_hi
    return {"kind": "sr", "src": src, "row": row, "absorptance": (a_lo, a_hi), "lo": 1 - a_hi, "hi": 1 - a_lo,
            "use": use, "why": why}


def _num(x):
    return f"{x:g}"


def _fmt(it):
    if it["kind"] == "vhc":
        if it["rho"] is None:
            body = f"{it['row']}: {it['lo']:.3f}" + (f"-{it['hi']:.3f}" if it["hi"] != it["lo"] else "") + " MJ/(m3 K)"
        else:
            r, c = it["rho"], it["cp"]
            rs = _num(r[0]) if r[0] == r[1] else f"{_num(r[0])}-{_num(r[1])}"
            cs = _num(c[0]) if c[0] == c[1] else f"{_num(c[0])}-{_num(c[1])}"
            val = f"{it['lo']:.3f}" + (f"-{it['hi']:.3f}" if abs(it["hi"] - it["lo"]) > 5e-7 else "")
            body = f"{it['row']}: {rs} kg/m3 x {cs} J/(kg K) = {val}"
            if tuple(c) == WOOD_CP and it["src"] != "FPL10":
                body += " (cp: FPL10 Table 4-8, 12 % MC; ASHRAE's wood cp 1.63 lies inside)"
    else:
        val = f"{it['lo']:.2f}" + (f"-{it['hi']:.2f}" if abs(it["hi"] - it["lo"]) > 5e-7 else "")
        if it["absorptance"]:
            a = it["absorptance"]
            ab = _num(a[0]) if a[0] == a[1] else f"{_num(a[0])}-{_num(a[1])}"
            body = f"{it['row']}: absorptance {ab} -> SR {val}"
        else:
            body = f"{it['row']}: SR {val}"
    tag = " (catalogue citation, not re-verified)" if it["src"] == "CAT" else ""
    s = f"{it['src']}: {body}{tag}"
    return s if it["use"] else f"not used ({it['why']}): {s}"


# ── shared evidence blocks ────────────────────────────────────────────────────
WOOD_CP = (1600, 1700)    # FPL10 Table 4-8, 12 % MC, 17-27 C
WOOD_EXCL = "cp above 1.9 kJ/(kg K) implies wood above 20 % MC (FPL10 Table 4-8); in-service air-dry wood is ~12 % MC"

GLASS_VHC = [
    VD("OKE87", "glass (2480 kg/m3), heat capacity", 1.66),
    V("ASHRAE21-33", "Glass, crown (soda-lime)", 2470, 750),
    V("ISO12524", "Glass 2 (soda-lime)", 2500, 750),
    V("ASHRAE21-T1", "Architectural (soda-lime float) glass", 2500, 840),
    V("ANNEX14", "Glass 1", 2500, 840),
    V("BEPAC", "Glass (India, I)", 2350, 880),
    V("BEPAC", "Glass, mirror and float (Netherlands, S)", 2500, 840),
    V("BEPAC", "Glass 4mm clear float (ESP, E)", 2500, 750),
    V("EPLUS-HOF05", "F09 Opaque spandrel glass", 2528, 880),
    V("IESVE", "Plate-Glass Cladding", 2710, 837),
]
GLASS_NOTE = "BR443: default cp of glass 750 J/(kg K) (same as ISO), so the ISO/ASHRAE ch.33 values fall below 1.90."

CONCRETE_VHC = [
    V("ISO12524", "medium density concrete 1-3", (1800, 2200), 1000),
    V("ISO12524", "high density concrete / reinforced concrete (1-2 %)", (2300, 2400), 1000),
    V("ASHRAE21-T1", "Sand and gravel or stone aggregate concretes", (2080, 2400), (800, 1000)),
    V("EPLUS-HOF05", "Concrete: sand and gravel or stone aggregate", (2080, 2400), 900),
    V("ANNEX14", "heavy concrete / heavy reinforced concrete", (2200, 2400), 840),
    V("IESVE", "Cast Concrete (Dense)", 2100, 840),
    V("IESVE", "Cast Concrete", 2000, 1000),
    V("EC2", "Standard Eurocode 2 concrete", 2200, 900),
    VD("OKE87", "concrete (2400 kg/m3), heat capacity", 2.11),
]
CONCRETE_SR = [
    S("OKE87", "concrete walls", 0.10, 0.35),
    S("RA79", "Concrete slab, grey, smooth", 0.36),
    S("LBL31721", "Threlkeld: new concrete 0.33, old concrete 0.22 (LBL-31721 text, Fig. 10)", 0.22, 0.33),
    SA("BEPAC", "Concrete and plain concrete tile", 0.65, 0.80),
    SA("ETB", "Concrete", 0.60),
    S("CAT", "Levinson & Akbari 2001 LBNL-48334: new OPC 0.35-0.40, weathered grey 0.25", 0.25, 0.40),
]
CONCRETE_POR = ("semi-porous", True,
                "Normal-weight concrete is capillary-active (catalogue: ~10-18 % open porosity); the catalogue keys it "
                "semi-porous, the review calls it porous, so two classes are credible.")

STEEL_VHC = [
    V("ISO12524", "steel", 7800, 450),
    V("ASHRAE21-33", "Steel (mild)", 7830, 500),
    V("EPLUS-HOF05", "F08 Metal surface", 7824, 500),
    V("ANNEX14", "Steel 1-2", 7800, (480, 530)),
    V("IESVE", "Steel", 7800, 480),
    V("BEPAC", "Steel (ESP E; Netherlands S)", 7800, (502, 505)),
    V("BEPAC", "Aluminium or steel siding (DOE-2, D)", 7680, 418),
    V("AAU", "steel (25 C)", 7104, 500),
]
ALUMINIUM_VHC = [
    V("ISO12524", "Aluminum", 2800, 880),
    V("ASHRAE21-33", "Aluminum (alloy 1100)", 2740, 896),
    V("ANNEX14", "Aluminum", 2700, 880),
    V("IESVE", "Aluminium", 2800, 896),
    V("BEPAC", "Aluminium (ESP, NBN, SPPS)", 2700, 880),
    V("INC", "Aluminium 6061", 2700, 896),
    V("AAU", "Aluminum (25 C)", 2761, 770),
    V("BEPAC", "Duraluminium (SPPS)", 2800, 580, use=False,
      why="cp 580 is inconsistent with every other Al-alloy value (770-905)"),
]

BRICK_VHC = [
    V("ASHRAE21-T1", "Brick, fired clay (1600-2400 rows; cp 0.80)", (1600, 2400), 800),
    V("ASHRAE21-T1", "Brick, fired clay 1120-1440 rows", (1120, 1440), 800, use=False,
      why="lightweight / hollow-unit densities, not a solid facing or load-bearing brick"),
    V("EPLUS-HOF05", "M01 100mm brick / Brick fired clay 1920-2080", (1920, 2080), 790),
    V("ASHRAE21-33", "Brick, building", 1970, 800),
    V("ANNEX14", "heavy brick", 2100, 840),
    V("IESVE", "Brickwork (Outer Leaf)", 1700, 800),
    V("IESVE", "Face Brick - BK04 (DOE-2)", 2083, 921),
    V("BEPAC", "Brick, outer leaf (ESP, E)", 2000, 650),
    V("BEPAC", "Brickwork, outer leaf (Netherlands, S)", 2100, 840),
    V("BEPAC", "Brick (ASHRAE, A)", 1920, 796),
    VD("OKE87", "brick (1830 kg/m3), heat capacity", 1.37),
]

CLAY_TILE_VHC = [
    V("IESVE", "Clay Tile", 1900, 800),
    V("BEPAC", "Roof tile / Tiles, hanging (CIBSE, C)", 1900, 800),
    V("BEPAC", "Tiles, clay (ESP, E)", 1900, 837),
    V("BEPAC", "Well burnt clay tiles (Netherlands, S)", 2000, 840),
    V("BEPAC", "Roof tiles, dry, rho 1800-2000 (SPPS, T)", (1800, 2000), 850),
    V("BEPAC", "Roof tiles, moist (SPPS, T)", 1900, 1010, use=False, why="moist condition"),
    V("ANNEX14", "terra cotta", 1700, 840),
    VD("OKE87", "tile (1920 kg/m3), heat capacity", 1.77),
    V("EPLUS-HOF05", "F14 Slate or tile", 1920, 1260, use=False,
      why="cp 1.26 is ASHRAE's 13 mm slate-shingle row; not a fired-clay value (the catalogue rejects it too)"),
]
CERAMIC_BODY_VHC = [
    V("BEPAC", "Ceramic tiles, dry (CSTC, T)", 2000, 850),
    V("BEPAC", "Floor tiles, dry (SPPS, T)", 1700, 850),
    V("BEPAC", "Floor bricks, ceramic tiles (Netherlands, S)", 1700, 840),
    V("BEPAC", "Terracotta tiles (NBN, T)", 1700, 840),
    V("BEPAC", "Clay tile paver (DOE-2, D)", 1920, 837),
    V("ISO12524", "Porcelain ceramic", 2300, 840, use=False, why="porcelain row; porcelain has its own entry"),
]

PLASTERBOARD_VHC = [
    V("BR443", "standard wallboard, density up to 700 kg/m3 x BR443 default cp", 700, 840),
    V("BR443", "higher density board, up to 900 kg/m3 x BR443 default cp", 900, 840),
    V("ISO12524", "Gypsum plasterboard", 900, 1000),
    V("ASHRAE21-T1", "Gypsum or plaster board", 640, 1150),
    V("EPLUS-HOF05", "G01a 19mm gypsum board", 800, 1090),
    V("IESVE", "Gypsum Plasterboard", 950, 840),
    V("BEPAC", "Gypsum or plaster board (DOE-2, D)", 800, 837),
    V("BEPAC", "Gypsum plaster board (ASHRAE, A)", 800, 1088),
    V("BEPAC", "Gypsum plaster board, rho 800-1400 (Netherlands, S)", 1100, 840),
]
PLASTERBOARD_FLAG = ("FLAG (citation): the catalogue's note 'ASHRAE HOF 2021 Ch 26 Gypsum or plaster board rho=641, "
                     "cp=879 -> 564' does not match that table, which gives 640 kg/m3 and 1.15 kJ/(kg K) (0.736).")

LIME_MORTAR_VHC = [
    V("EPLUS-HOF05", "Concrete: Cement/lime - mortar - and stucco", (1280, 1920), 900),
    V("BEPAC", "Cement and lime plastering (Netherlands, S)", 1600, 840),
    V("BEPAC", "Limestone mortar (NBN, T)", 1600, 840),
    V("BEPAC", "Limestone mortar, moist (NBN, T)", 1600, 840, use=False, why="moist condition (same product)"),
]

SOIL_VHC = [
    V("ASHRAE21-33", "Sand", 1520, 800),
    V("BEPAC", "Earth, common (ESP, E)", 1460, 879),
    V("BEPAC", "Alluvial clay, 40 % sands (India, I)", 1958, 840),
    V("BEPAC", "Black cotton clay (India, I)", (1683, 1899), 880),
    V("IESVE", "Soil", 1842, 837),
    V("IESVE", "Cultivated sandy soil 12.5-25 % moisture", (1800, 2000), (1190, 1480)),
    V("IESVE", "Cultivated clay soil 12.5-25 % moisture", (1800, 2000), (1250, 1550)),
    V("IESVE", "London Clay", 1900, 1000),
    V("IESVE", "Cultivated peat soil 133-366 % moisture", (700, 1100), (3300, 3650), use=False,
      why="organic peat, not the mineral soil the entry describes"),
    V("CAT", "ASHRAE HOF 2021 ch.26 'Soils' (Salomone & Marlowe 1989): dry loam", 1500, 900),
]
SOIL_SR = [
    S("OKE87", "soils (dark wet to light dry)", 0.05, 0.40),
    S("RA79", "Desert soil, natural", 0.29),
]

WOOD_SR = [
    S("RA79", "Shake cedar wood shingles, new, oiled / unoiled", 0.28, 0.32),
    S("WG66", "Wood (freshly planed)", 0.40),
]

TEXTILE_SR = [
    SA("BEPAC", "Cloth, cotton, black / deep blue / red; wool black; felt black", 0.562, 0.98),
]

PAINT_SR = [
    S("OKE87", "paints: whitewash 0.50-0.90; black 0.02-0.15", 0.02, 0.90),
    S("RA79", "painted walls (wood paneling avocado green 0.15 ... painted slump block pearl white 0.74)", 0.15, 0.74),
    S("BB97", "white roof coatings (Table 1)", 0.74, 0.85),
]

# ── the table ─────────────────────────────────────────────────────────────────
# entry: vhc evidence, vhc notes, sr evidence, sr notes, (porosity_final, porosity_borderline, porosity_note)
T = {}


def E(entry, vhc, sr, por, vnote=(), snote=()):
    T[entry] = {"vhc": vhc, "vnote": list(vnote), "sr": sr, "snote": list(snote), "por": por}


E("aac_block_chinese",
  [V("ASHRAE21-T1", "Aerated concrete (oven-dried)", (430, 800), 840),
   V("CSTB", "cellular concrete 1-3", (400, 800), 1000),
   V("AAUREV", "Autoclaved aerated concrete (Xella)", 390, 850),
   V("AAUREV", "Aerated concrete YTONG", 386, 1000),
   V("IESVE", "Aerated Concrete Block", 750, 1000),
   V("IESVE", "Aerated Concrete Slab", 500, 840),
   V("CAT", "ISO 10456 aerated concrete / GB/T 11968 grade B05", 500, 1000)],
  [S("RA79", "Colored slump block, plain (light cementitious masonry)", 0.44),
   S("RA79", "Painted slump block / masonry, white shades", 0.65, 0.74),
   S("CAT", "fresh cream/white cementitious (attributed to Berdahl & Bretz 1997; that paper has no such row)", 0.65)],
  ("porous", False, "Autoclaved aerated concrete: 65-80 % open porosity, capillary-absorbent; porous in every source."),
  vnote=["AAC block grades span ~300-800 kg/m3 (GB/T 11968 B03-B08, catalogue note); the 600-800 grades are medium."],
  snote=["No measured SR of bare AAC found; bounded by light cementitious masonry (RA79)."])

E("acoustic_ceiling_tile",
  [V("ASHRAE21-T1", "Acoustical tile", (340, 370), (600, 800)),
   V("ASHRAE21-T1", "Tile and lay-in panels, plain or acoustic", 290, 590),
   V("EPLUS-HOF05", "F16 Acoustic tile", 368, 590),
   V("IESVE", "Acoustical Tile - Mineral Fibreboard", 290, 800),
   V("BEPAC", "Acoustic tile (DOE-2, D)", 288, 1340)],
  [S("CAT", "Armstrong light reflectance of white ACT 0.80-0.86 (visible LR used as SR proxy)", 0.78, 0.86),
   S("BB97", "white TiO2 coatings (analog for a white painted face)", 0.74, 0.85)],
  ("porous", False, "Mineral-fibre or glass-fibre board, >80 % open porosity."),
  snote=["Solar reflectance of ceiling tiles not found; visible light reflectance and white coatings used as proxies."])

E("adobe",
  [V("CAT", "Parra-Saldivar & Batty 2006: rho ~1700, cp 880-1200", 1700, (880, 1200)),
   V("CAT", "Meza et al. 2021", 1570, 1209),
   V("BEPAC", "Brick, mud (India, I, at 50 C)", 1731, 880),
   V("AAU", "Clay for unfired bricks (measured)", 1788, 545)],
  [S("OKE87", "soils (dark wet 0.05 to light dry 0.40)", 0.05, 0.40, use=False, why="includes dark wet soils"),
   S("OKE87", "desert", 0.20, 0.45),
   S("RA79", "Burnt adobe block walls 0.34-0.36; desert soil 0.29", 0.29, 0.36),
   S("CAT", "regional adobe 0.18-0.32 (catalogue region notes)", 0.18, 0.32)],
  ("porous", False, "Unfired earth, 28-38 % open porosity."),
  snote=["Dry earth: the catalogue's regional values for the dark end, Oke's desert surfaces for the light end."])

E("aluminum", ALUMINIUM_VHC,
  [SA("BEPAC", "Aluminium (polished)", 0.10, 0.40),
   SA("BEPAC", "Aluminium (dull, rough polish)", 0.40, 0.65),
   SA("ETB", "Aluminum, polished 0.30; anodized 0.15", 0.15, 0.30),
   S("CAT", "Berdahl & Bretz 1997 'bare aluminum 0.60-0.65' (not in that paper)", 0.55, 0.65)],
  ("non-porous", False, "Dense metal."),
  snote=["Bare aluminium, dull to polished. Painted or powder-coated frames take the coating's SR."])

E("aluminum_composite_panel",
  ALUMINIUM_VHC + [V("ISO12524", "Polyethylene (low density) core", 920, 2200),
                   V("INC", "Polyethylene, HD (at ~300K) core", 959, 2000),
                   VD("CAT", "volume-weighted 4 mm panel (0.3 Al + 3.4 PE + 0.3 Al)", 2.2)],
  [S("CAT", "CRRC metal-wall panels: white PVDF 0.70-0.82 ... dark anodized 0.08-0.15", 0.08, 0.82),
   S("EPA08", "ENERGY STAR steep-slope metal products, initial SR", 0.20, 0.90, use=False,
     why="roofing products, kept as context only")],
  ("non-porous", False, "Aluminium skins and a non-cellular polymer core."),
  vnote=["Both the aluminium skins and the polyethylene core are above 1.90; fire-retardant mineral-filled cores were "
         "not sourced. The catalogue's 'classified LOW because 4 mm' remark is areal reasoning; its stored class is high."])

E("asphalt_bitumen",
  [V("ASHRAE21-33", "Asphalt", 2110, 920),
   VD("OKE87", "asphalt (2110 kg/m3), heat capacity", 1.94),
   V("IESVE", "Asphalt", 1700, 1000),
   V("IESVE", "Asphalt Mastic Roofing", 2325, 837),
   V("BEPAC", "Poured asphalt (NBN, T)", 2100, 920),
   V("CAT", "ASHRAE 'Asphalt (bitumen with inert fill)' 1602 kg/m3 x cp ~1050", 1602, 1050),
   V("BEPAC", "Asphalt (ESP, E)", 2300, 1700, use=False, why="cp 1700 is far above every other asphalt value")],
  [S("EPA08", "new asphalt ~0.05 rising to 0.15-0.20 with age", 0.05, 0.20),
   S("OKE87", "asphalt", 0.05, 0.20),
   SA("BEPAC", "Asphalt (new) 0.91-0.93; weathered 0.82-0.89", 0.82, 0.93),
   S("RA79", "Weathered asphalt driveway", 0.19)],
  ("semi-porous", True, "Dense-graded mixes (3-8 % air voids) are near-impermeable; porous asphalt (18-22 %) is porous."))

E("bamboo_finish",
  [V("CAT", "Shah et al. 2016: laminated bamboo rho 700-1100, cp 1700-1800", (700, 1100), (1700, 1800))],
  [S("CAT", "light-tan bamboo finish 0.42; carbonised ~0.25", 0.25, 0.42)] + WOOD_SR,
  ("semi-porous", True, "Factory lacquer ignored (rule). Compressed bamboo: catalogue 4-8 % cell-wall porosity; "
                        "lignocellulosic like wood, which the catalogue keys porous."),
  vnote=["Only the catalogue's source; strand-woven flooring at the dense end reaches the high band."])

E("bamboo_structural",
  [V("CAT", "Shah et al. 2016: Guadua rho 600-900, cp 1700-1800", (600, 900), (1700, 1800))],
  [S("CAT", "natural bamboo 0.35-0.45", 0.35, 0.45)],
  ("semi-porous", True, "Culm wall 8-12 % porosity (catalogue); wood-like hygroscopic material."))

E("brick_clay_facing", BRICK_VHC,
  [S("RA79", "brick walls (brown scratch 0.28 ... buff plain 0.51)", 0.28, 0.51),
   S("OKE87", "brick walls", 0.20, 0.40),
   SA("ETB", "Brick, common light red 0.55; common red 0.68; wire cut red 0.52", 0.52, 0.68),
   S("CAT", "red clay brick 0.25-0.35", 0.25, 0.35)],
  ("porous", True, "Fired clay facing brick absorbs 4.5-17 % by mass (ASTM C216 per catalogue); dense wire-cut units "
                   "are semi-porous, common bricks porous."))

E("brick_exterior_masonry", BRICK_VHC,
  [S("OKE87", "brick walls", 0.20, 0.40),
   SA("BEPAC", "Brick (dark)", 0.63, 0.89),
   S("RA79", "brown brick walls", 0.28, 0.36),
   S("CAT", "red/brown load-bearing brick 0.22-0.32", 0.22, 0.32)],
  ("semi-porous", True, "Catalogue: 0.12-0.18 m3/m3 open porosity; other sources key solid brick porous."),
  vnote=["Hollow clay block (catalogue region note, ~0.81) is a different product and is not included."])

E("brick_sand_lime_calcium_silicate",
  [V("BEPAC", "Calcium silicate brick (Netherlands, S)", 2000, 840),
   V("CAT", "ISO 10456 / EN 771-2 calcium silicate brick rho 1600-2200, cp 900-1000", (1600, 2200), (900, 1000))],
  [S("RA79", "light cementitious masonry: plain slump block 0.44; white-painted masonry 0.65-0.74", 0.44, 0.74),
   S("CAT", "white/cream masonry 0.55-0.68 (attributed to Berdahl & Bretz 1997; not in that paper)", 0.55, 0.68)],
  ("semi-porous", True, "CHANGED from non-porous: the catalogue's own notes give 8-14 % water absorption by mass "
                        "(volumetric ~15-22 %), so the unit is not impermeable; the 'dense class convention' it used is "
                        "not the review's liquid-absorption definition. Porous is also credible."),
  snote=["No measured SR of bare calcium-silicate brick found; light-masonry analogs."])

E("carpet",
  [V("ISO12524", "Carpet or textile flooring (as listed by Johra)", 260, 1300),
   V("EPLUS-HOF05", "F17 Carpet", 288, 1380),
   V("IESVE", "Wilton Carpet", 186, 1360),
   V("BEPAC", "Carpet, synthetic (ESP, E)", 160, 2500)],
  TEXTILE_SR + [S("CAT", "IES Lighting Handbook medium-gray carpet luminous reflectance ~0.20 (proxy)", 0.15, 0.22)],
  ("porous", False, "Fibrous pile, 80-95 % voids."),
  snote=["Colour-dependent; textile absorptances (BEPAC/CIBSE) cover black to red cloth."])

E("ceramic_tile_glazed", CERAMIC_BODY_VHC + [V("CAT", "Garcia et al. 2011 ceramic body", 2000, 840)],
  [SA("ETB", "White Dutch tile 0.18; brick, glazed 0.35", 0.18, 0.35),
   SA("BEPAC", "Tile (light)", 0.3, 0.5),
   S("CAT", "LBNL Cool Colors white glazed ceramic 0.75-0.80", 0.70, 0.80),
   S("CAT", "coloured glazes: cobalt ~0.25, green ~0.35 (catalogue, glazed roof tile)", 0.25, 0.35)],
  ("semi-porous", True, "Rule: the body, not the glaze. Non-porcelain bodies span ISO 13006 BIb-BIII (0.5->10 % "
                        "absorption): semi-porous for floor-grade BIIa/BIIb, porous for BIII wall tile."),
  vnote=["Body only (rule). Denser BIb stoneware (near porcelain) was not sourced; porcelain has its own entry."])

E("ceramic_tile_porcelain",
  [V("ISO12524", "Porcelain ceramic", 2300, 840),
   V("CAT", "EPD S-P-06762 rho 2380-2450 x Garcia et al. 2011 cp 840", (2380, 2450), 840)],
  [SA("ETB", "Porcelain", 0.50),
   SA("BEPAC", "Tile (light)", 0.3, 0.5),
   S("CAT", "Daltile cool-roof porcelain paver ~0.55", 0.50, 0.55),
   S("CAT", "coloured glazes: cobalt ~0.25 (catalogue, glazed roof tile)", 0.25)],
  ("non-porous", False, "ANSI A137.1 / ISO 13006: <=0.5 % absorption (rule: porcelain = non-porous)."),
  vnote=["ASHRAE21-33 'Porcelain' (cp 750, source unknown; density printed 260 kg/m3, evidently a misprint) not used.",
         "All sourced values sit just above 1.90 (1.93-2.06); the catalogue marks the class contested."])

E("ceramic_tile_unglazed", CERAMIC_BODY_VHC + [V("IESVE", "Clay Tile", 1900, 800),
                                              V("ANNEX14", "terra cotta", 1700, 840),
                                              V("CAT", "Garcia et al. 2011", 2000, 840)],
  [S("BB97", "red clay tile", 0.33),
   S("RA79", "Red clay mission tile", 0.26),
   SA("BEPAC", "Clay tiles (red/brown)", 0.60, 0.69),
   SA("ETB", "Tile, clay red", 0.64)],
  ("semi-porous", True, "Quarry tile 3-7 % absorption (semi-porous); terracotta / saltillo >10 % (porous)."))

E("charred_wood_shou_sugi_ban",
  [V("ASHRAE21-T1", "Western red cedar 350; Eastern white pine 400 (softwood substrates)", (350, 400), WOOD_CP),
   V("ASHRAE21-T1", "Douglas fir/larch 535-580; Southern pine 570-660", (535, 660), WOOD_CP),
   V("CAT", "substrate Cryptomeria (sugi) rho 380-400 x cp 1630", (380, 400), 1630),
   V("CAT", "char layer only (Friquin 2010): rho 200-400 x cp ~1000", 300, 1000, use=False,
     why="the char is a 2-10 mm surface layer; the bulk substrate is the wood")],
  [S("CAT", "near-black carbon surface 0.04-0.12 (attributed to Berdahl & Bretz 1997; not in that paper)", 0.04, 0.12),
   S("OKE87", "black paint (analog for a carbon-black surface)", 0.02, 0.15, use=False, why="paint analog only"),
   SA("ETB", "Graphite", 0.84)],
  ("porous", False, "CHANGED from semi-porous: the catalogue's class described the char skin; the rule takes the bulk "
                    "substrate, a softwood, which the catalogue keys porous."),
  vnote=["FLAG: catalogue value 0.30 is the char layer, not the bulk substrate (softwood). Range = the substrate woods "
         "named by the catalogue (sugi, pine, larch, cedar)."])

E("chinese_glazed_roof_tile", CLAY_TILE_VHC + [V("CAT", "GB/T 21149-2017 rho 1900-2100 x cp 840", (1900, 2100), 840)],
  [S("CAT", "CRRC glazed clay tile aged 0.35-0.62; yellow ~0.60, green ~0.35, cobalt ~0.25", 0.25, 0.62),
   S("EPA08", "cool-coloured tiles (initial)", 0.25, 0.70, use=False, why="cool-pigment products, context only")],
  ("semi-porous", True, "Rule: the body. Fired body 6-12 % absorption (catalogue): semi-porous to porous."))

E("chinese_gray_brick_qingzhuan",
  [V("CAT", "Wang et al. 2017 qingzhuan rho 1700 x cp 900 (alt. ASHRAE cp 800)", 1700, (800, 900)),
   VD("OKE87", "brick (1830 kg/m3), heat capacity", 1.37)],
  [S("OKE87", "brick walls", 0.20, 0.40),
   SA("BEPAC", "Brick (dark)", 0.63, 0.89, use=False, why="includes blue-black engineering bricks"),
   S("CAT", "medium-gray mineral surface 0.30-0.40", 0.30, 0.40)],
  ("porous", False, "GB 5101: 8-15 % absorption by mass; fired common brick."))

E("clay_brick_tropical",
  [V("CAT", "Hall & Hamilton 2015: rho 1500-1800 x ASHRAE cp 800", (1500, 1800), 800),
   V("EPLUS-HOF05", "Brick - fired clay 1440-1760 kg/m3", (1440, 1760), 790),
   V("BEPAC", "Brick, burned (Netherlands, S)", (1300, 1700), 840),
   V("BEPAC", "Brick, burnt (India, I, at 50 C)", 1820, 880)],
  [S("OKE87", "brick walls", 0.20, 0.40),
   S("RA79", "light red scratch brick 0.38; orange ruffled brick 0.41", 0.38, 0.41),
   SA("ETB", "Brick, common light red 0.55; common red 0.68", 0.55, 0.68)],
  ("porous", False, "IS 1077: up to 20 % absorption by mass; low-fired brick."))

E("clay_roof_tile", CLAY_TILE_VHC + [V("CAT", "ASHRAE 'Brick, fired clay' analog", 1920, 800)],
  [S("BB97", "red clay tile", 0.33),
   S("RA79", "Red clay mission tile", 0.26),
   S("EPA08", "traditional clay or concrete tiles", 0.10, 0.30),
   SA("BEPAC", "Clay tiles (red/brown) 0.60-0.69; (purple, dark) 0.81-0.82", 0.60, 0.82),
   SA("ETB", "Tile, clay red", 0.64)],
  ("porous", True, "ASTM C1167 grades: 6-20 % absorption by mass, semi-porous to porous."))

E("cob",
  [V("CAT", "Goodhew & Griffiths 2005: rho ~1500 x cp ~1000", 1500, 1000),
   V("BEPAC", "Earth, common (ESP, E)", 1460, 879)],
  [S("OKE87", "soils", 0.05, 0.40, use=False, why="includes dark wet soils"),
   S("OKE87", "desert", 0.20, 0.45),
   S("CAT", "earth wall 0.28 (lime-washed cob ~0.60 is the coating)", 0.28),
   S("RA79", "Desert soil, natural", 0.29)],
  ("porous", False, "Open porosity 30-42 % (catalogue)."),
  snote=["Bare earth only; a lime-wash coat (~0.60) is excluded (coating)."])

E("compressed_earth_block",
  [V("CAT", "Ben Mansour et al. 2016 rho 1610-2194 x cp 900", (1610, 2194), 900),
   V("CAT", "Turco et al. 2024 average rho ~1800 x cp 900", 1800, 900)],
  [S("CAT", "EPA stabilised earth 0.25-0.38", 0.25, 0.38),
   S("OKE87", "soils (light dry)", 0.40)],
  ("porous", False, "Mean open porosity ~24 % (catalogue)."),
  vnote=["Only the catalogue's sources; the densest pressed blocks reach the high band."])

E("concrete_cast_in_place", CONCRETE_VHC, CONCRETE_SR, CONCRETE_POR)

E("concrete_pavement", CONCRETE_VHC,
  [S("EPA08", "conventional pavements, asphalt and concrete together", 0.05, 0.40, use=False,
     why="the 0.05 end is new asphalt"),
   S("CAT", "EPA Cool Pavements Fig. 4: new concrete ~0.40, aged ~0.25", 0.25, 0.40)] + CONCRETE_SR[:2],
  ("semi-porous", True, "Dense pavement concrete 10-15 % (catalogue, semi-porous); pervious concrete 15-35 % porous; "
                        "the review calls concrete porous."),
  vnote=["Pervious concrete (~1800 kg/m3, catalogue region note) lies inside the range."])

E("concrete_precast", CONCRETE_VHC,
  CONCRETE_SR + [S("CAT", "Levinson & Akbari 2001: new precast with OPC 0.35-0.45", 0.35, 0.45),
                 S("RA79", "colored / plain concrete masonry units 0.31-0.44", 0.31, 0.44)],
  CONCRETE_POR,
  vnote=["AAC panels called 'precast' in some regions belong to aac_block_chinese."])

E("concrete_roof_tile",
  [V("IESVE", "Concrete Tiles", 2100, 837),
   V("BEPAC", "Conc. tiles (ESP, E)", 2100, 837),
   V("BEPAC", "Conc. roof tiles, dry (SPPS, T)", 2100, 930),
   V("BEPAC", "Conc. roof tiles, moist (SPPS, T)", 2100, 1000, use=False, why="moist condition"),
   V("CAT", "rho ~2100 x cp 840 (ASHRAE concrete rows)", 2100, 840)],
  [S("BB97", "red concrete tile (Parker et al.)", 0.18),
   S("EPA08", "traditional clay or concrete tiles", 0.10, 0.30),
   SA("BEPAC", "Concrete and plain concrete tile", 0.65, 0.80),
   SA("ETB", "Tile, concrete uncolored 0.65; black 0.91", 0.65, 0.91),
   S("CAT", "CRRC gray concrete tile ~0.25 (aged 0.20)", 0.20, 0.28)],
  ("semi-porous", True, "EN 490 / ASTM C1492: 6-13 % porosity (catalogue); concrete is also keyed porous."))

E("coral_aggregate_concrete",
  [V("CAT", "Da et al. 2016 rho 1700-2000 x Hao et al. 2021 cp ~900", (1700, 2000), 900)],
  [S("CAT", "Levinson et al. 2010 weathered light concrete 0.40-0.55", 0.40, 0.55),
   SA("ETB", "Concrete", 0.60),
   S("RA79", "Colored slump block, plain", 0.44)],
  ("porous", False, "Open porosity 16-24 % plus vesicular coral clasts (catalogue)."),
  vnote=["Only the catalogue's source."])

E("cork",
  [V("BEPAC", "Cork tiles (ESP, E)", 530, 1800),
   V("IESVE", "Cork Tiles", 530, 1800),
   V("CAT", "ASHRAE 'Linoleum/cork tile' 465 kg/m3 x cp ~1900", 465, 1900),
   V("BEPAC", "Cork / cork board (insulation, 100-160 kg/m3)", (100, 160), (1760, 1888), use=False,
     why="insulation cork board, not the cork tile the entry describes")],
  [SA("ETB", "Cork", 0.45),
   S("CAT", "natural cork ~0.30 (attributed to Oke; not in Oke's table)", 0.22, 0.32)],
  ("semi-porous", True, "CHANGED from porous: the catalogue's class rested on air porosity of closed suberin cells while "
                        "its own note gives <3 % water absorption (EN 12087); the rule asks for liquid uptake. Agglomerated "
                        "tiles absorb at granule boundaries, so porous remains credible."))

E("corrugated_metal_tropical", STEEL_VHC,
  [SA("BEPAC", "Iron, galvanised (new) 0.64-0.66; (aged/very dirty) 0.89-0.92", 0.64, 0.92),
   SA("ETB", "Iron, galvanized new 0.64; dirty 0.92", 0.64, 0.92),
   S("LBL31721", "measured corrugated metal roof albedo 0.17 (LBL-31721 text)", 0.17),
   S("CAT", "CRRC bare galvanized/Zincalume new 0.60-0.67, 3-yr 0.25-0.40", 0.25, 0.67)],
  ("non-porous", False, "Galvanised / Zincalume steel sheet."))

E("cross_laminated_timber_clt",
  [V("ASHRAE21-T1", "Hem/fir, spruce/pine/fir 390-500; Spruce 400", (390, 500), WOOD_CP),
   V("ASHRAE21-T1", "Douglas fir/larch", (535, 580), WOOD_CP),
   V("CAT", "FPInnovations CLT Handbook rho 490 x cp 1600", 490, 1600),
   V("CAT", "ETA-11/0190 rho 480 x cp 1600", 480, 1600)],
  [S("CAT", "fresh softwood 0.35-0.50; weathered CLT 0.25-0.30", 0.25, 0.50)] + WOOD_SR,
  ("porous", False, "Softwood lamellae."))

E("eifs_stucco",
  [V("ASHRAE21-T1", "Expanded polystyrene, molded beads (cp 1.5)", (16, 29), 1500),
   V("EPLUS-HOF05", "Expanded polystyrene, molded beads 16-32 kg/m3", (16, 32), 1210),
   V("ANNEX14", "EPS 1-5", (11, 30), 1470),
   V("AAUREV", "Mineral wool boards (DELPHIN 646-648) for mineral-wool ETICS", (112, 168), 840),
   VD("CAT", "assembly average: 75 mm EPS + 10 mm render (area-weighted)", 0.08),
   V("EPLUS-HOF05", "F06 EIFS finish (lamina)", 1856, 840, use=False,
     why="the lamina is the applied finish system (rule: coatings ignored)"),
   V("BEPAC", "Decorative render (synthetic resin), SPPS", 1100, 900, use=False,
     why="the lamina is the applied finish system (rule: coatings ignored)")],
  [S("CAT", "LBNL Cool Walls light EIFS 0.55-0.65 (aged 0.45)", 0.45, 0.65),
   S("RA79", "coloured / painted masonry and stucco 0.21-0.74 (adobe red ... pearl white)", 0.21, 0.74)],
  ("non-porous", True, "CHANGED from semi-porous: the catalogue class described the assembly (render over foam). "
                       "Bulk substrate = the insulation board: closed-cell EPS (non-porous, as the catalogue keys "
                       "foam); mineral-wool ETICS boards are porous."),
  vnote=["DECISION + FLAG: 'bulk substrate' of EIFS = the insulation board; the 2-10 mm base/finish lamina is an "
         "applied coating system and is ignored by the rule. The catalogue's 0.08 is an area-weighted assembly value "
         "(not a material value) that happens to lie in the same (low) band. Read as the render instead, the material "
         "would be medium (E+ F06 1.56).",
         "Caution for final_common.PLASTER_GROUP: it includes eifs_stucco, so a painted wall/ceiling's group union "
         "reaches 0.016; interior painted surfaces are never EIFS."])

E("engineered_wood",
  [V("ASHRAE21-T1", "Plywood (douglas fir) / plywood-wood panels", (450, 540), 1880),
   V("ASHRAE21-T1", "Oriented strand board (OSB)", 650, 1880),
   V("EPLUS-HOF05", "Plywood (Douglas Fir) / G02 16mm plywood", (540, 544), 1210),
   V("ISO12524", "Plywood 4-8", (300, 1000), 1600),
   V("ISO12524", "Oriented strand board (OSB) 1", 650, 1700),
   V("BR443", "plywood typical density 500 x BR443 plywood cp", 500, 1700),
   V("IESVE", "Plywood - PW01 (DOE-2)", 545, 1213),
   V("BEPAC", "Plywood, dry (NBN, T)", 600, 1880),
   V("BEPAC", "Plywood (Netherlands, S)", 700, 1880),
   V("BEPAC", "Plywood (ESP, E)", 700, 1420),
   V("BEPAC", "Plywood (India, I)", 640, 1760),
   V("BEPAC", "Plywood (ESP, E)", 560, 2500, use=False, why=WOOD_EXCL)],
  [S("CAT", "plywood ~0.35 (attributed to ASHRAE HOF 2021 ch.26 Table 2, which is an air-space emittance table)",
     0.28, 0.38)] + WOOD_SR,
  ("porous", False, "Veneers / strands of wood, ~55 % void fraction (catalogue)."),
  snote=["Unfinished plywood/OSB. Painted doors and panels take the paint's SR."])

E("exposed_aggregate_concrete", CONCRETE_VHC,
  CONCRETE_SR + [S("CAT", "Levinson et al. 2010 aggregate-exposed 0.30-0.55; dark basalt ~0.20", 0.20, 0.55),
                 S("RA79", "Pea gravel covered roofs, dark to light blend", 0.12, 0.34)],
  CONCRETE_POR)

E("fabric_upholstery",
  [V("TEXT", "Cotton 1 / hemp / viscose fabrics", (326.74, 398.47), 1250),
   V("CAT", "Hens 'Building Physics' upholstery rho ~130 x cp ~1300", 130, 1300),
   V("IESVE", "Simulated Sheeps Wool", 198, 1360)],
  TEXTILE_SR + [S("CAT", "IES fabric luminous reflectance ~0.30 (proxy)", 0.25, 0.32)],
  ("porous", False, "Woven textile over foam, >80 % voids."))

E("fiber_cement_board",
  [V("ASHRAE21-T1", "Fiber/cement board 1000-1400", (1000, 1400), 840),
   V("ASHRAE21-T1", "Cement board", 1150, 840),
   V("CAT", "ISO 10456 fibre cement rho 1200-1400 x cp 840", (1200, 1400), 840),
   V("ASHRAE21-T1", "Fiber/cement board 300-400 (cp 1.88)", (300, 400), 1880, use=False,
     why="cement-bonded wood-fibre board, not fibre-cement siding/board"),
   V("ASHRAE21-T1", "Asbestos/cement board", 1900, 1000, use=False, why="legacy asbestos-cement product")],
  [S("CAT", "CRRC fibre-cement: white 0.70-0.80 ... dark 0.06-0.15; unprimed grey ~0.30", 0.06, 0.80),
   SA("BEPAC", "Asbestos cement (new) 0.61; (very dirty) 0.83", 0.61, 0.83)],
  ("semi-porous", False, "ASTM C1185 water absorption 10-12 % by mass (catalogue)."))

E("foam_insulation_exposed",
  [V("ASHRAE21-T1", "Expanded polystyrene, molded beads", (16, 29), 1500),
   V("ASHRAE21-T1", "Extruded polystyrene", (22, 58), 1500),
   V("ASHRAE21-T1", "Polyisocyanurate", (26, 37), 1500),
   V("EPLUS-HOF05", "Expanded polystyrene, molded beads / extruded", (16, 32), 1210),
   V("ANNEX14", "EPS 1-5", (11, 30), 1470)],
  [S("CAT", "white EPS 0.65; pink XPS ~0.35; blue XPS ~0.25", 0.25, 0.65)],
  ("non-porous", False, "Closed-cell XPS / PIR; molded EPS takes up 2-4 % by volume between beads."),
  snote=["Manufacturer values only (catalogue); foil-faced boards would be much higher."])

E("glass_block", GLASS_VHC + [V("IESVE", "Glass Block", 2500, 837),
                              V("BEPAC", "Glass bricks (SBR, T)", 2500, 840),
                              VD("CAT", "assembly with cavity on full-block volume: rho ~400 x cp 879 = 0.352, "
                                        "representative 0.38", 0.352, 0.38, use=False,
                                why="assembly volume (cavity included); the material is soda-lime glass")],
  [S("EPLUS-GLASS", "CLEAR 2.5-12MM / LOW IRON front SR (one pane)", 0.064, 0.080),
   S("CAT", "LBNL IGDB / EN 410 glass-block records ~0.15", 0.15)],
  ("non-porous", False, "Soda-lime glass; the hermetic cavity is not porosity."),
  vnote=["FLAG: catalogue value 0.38 is on assembly volume (hollow unit, ~400 kg/m3). The material is glass, so the "
         "range is the soda-lime glass range. " + GLASS_NOTE],
  snote=["No measured SR of a glass block found; bounded by single clear panes and the catalogue value."])

for _g, _sr, _sn in (
        ("glass_clear_float",
         [S("EPLUS-GLASS", "CLEAR 2.5MM-12MM, LOW IRON 2.5-5MM", 0.064, 0.080),
          S("IESVE", "Clear Float 4-12mm", 0.06, 0.07),
          S("OKE87", "glass, zenith angle <40 deg", 0.08)], []),
        ("glass_tempered",
         [S("EPLUS-GLASS", "CLEAR 2.5MM-12MM", 0.064, 0.075),
          S("IESVE", "Clear Float 4-12mm", 0.06, 0.07),
          S("CAT", "NFRC 300 clear tempered rho_e 0.08", 0.08)], ["Tempering does not change the optics of float glass."]),
        ("glass_frosted",
         [S("EPLUS-GLASS", "CLEAR 2.5MM-12MM (float before etching)", 0.064, 0.075),
          S("CAT", "LBNL IGDB/NFRC 300 hemispherical ~0.10", 0.10)],
         ["No measured SR of acid-etched glass found; bounded by clear float and the catalogue value."]),
        ("glass_tinted",
         [S("EPLUS-GLASS", "BRONZE/GREY/GREEN/BLUE 3-12MM", 0.044, 0.063),
          S("IESVE", "'Antisun' float bronze/grey/green/blue 0.04-0.06; 'Spectrafloat' bronze 0.10", 0.04, 0.10),
          S("CAT", "LBNL IGDB tinted float ~0.05", 0.05)], []),
        ("glass_curtain_wall",
         [S("EPLUS-GLASS", "LoE CLEAR/TINT, PYR, REF A-D CLEAR/TINT 6MM (front)", 0.09, 0.341),
          S("IESVE", "Stopsol 0.20-0.27, Suncool 0.09-0.32, Kappafloat 0.16-0.20", 0.09, 0.32),
          S("CAT", "LBNL IGDB typical low-e IGU exterior 0.15-0.30", 0.15, 0.30)],
         ["Exterior (front) reflectance of coated / low-e / reflective units."]),
        ("mirror_reflective_glass",
         [S("EPLUS-GLASS", "REF A-D CLEAR/TINT 6MM (front)", 0.09, 0.341),
          S("IESVE", "Reflectafloat 0.28; Stopsol 0.20-0.27; Suncool 0.09-0.32; Luxguard 0.07-0.27", 0.07, 0.32),
          S("CAT", "LBNL IGDB reflective glass 0.25-0.55", 0.25, 0.55)],
         ["Reflective coated glazing as the entry describes. Back-silvered household mirrors (which Stage 1 'mirror' "
          "points map to) reflect far more of the beam; no SR source was found for them (glass is excluded from "
          "Q-HOT/Q-WARM)."]),
):
    E(_g, GLASS_VHC, _sr, ("non-porous", False, "Soda-lime glass; coatings and etching do not change the bulk."),
      vnote=[GLASS_NOTE], snote=_sn)

E("glulam",
  [V("ASHRAE21-T1", "Hem/fir, spruce/pine/fir 390-500; Spruce 400", (390, 500), WOOD_CP),
   V("ASHRAE21-T1", "Douglas fir/larch", (535, 580), WOOD_CP),
   V("CAT", "ASHRAE Douglas fir/larch 530 x cp 1630 (GL24h/GL28h)", 530, 1630)],
  [S("CAT", "oiled/natural softwood 0.30-0.45", 0.30, 0.45)] + WOOD_SR,
  ("porous", False, "Softwood laminations."))

E("grass_turf", SOIL_VHC + [V("CAT", "Sailor & Hagos 2011: moist soil substrate rho ~1200 x cp ~1000", 1200, 1000)],
  [S("OKE87", "grass (long to short)", 0.16, 0.26),
   S("CAT", "Oke Table 1.1 short green vegetation 0.20-0.25; dormant turf 0.15", 0.15, 0.25)],
  ("porous", False, "Rooted mineral soil >=40 % porosity."),
  vnote=["Bulk substrate = the rooted soil; moist soils reach the high band."])

E("gravel_crushed_stone",
  [V("IESVE", "Gravel (loose bed)", 1840, 840),
   V("IESVE", "Stone Chippings", 1800, 1000),
   V("IESVE", "Roof Gravel/Slag - RG01", 1674, 881),
   V("CAT", "bulk gravel rho ~1600 x cp ~900", 1600, 900),
   V("ISO12524", "source rock: sedimentary 2600 / crystalline 2800 kg/m3", (2600, 2800), 1000)],
  [S("RA79", "Pea gravel covered, dark to light blend 0.12-0.34; white marble chips 0.49", 0.12, 0.49),
   S("CAT", "EPA gravel ballast 0.20-0.35", 0.20, 0.35)],
  ("porous", True, "A loose bed is permeable (30-40 % inter-particle voids); the grains themselves range from "
                   "non-porous (granite, basalt) to semi-porous (limestone)."),
  vnote=["DECISION: the definition ('a thick, solid block of this material') reads as the source rock (high), the "
         "catalogue's value is the loose bed (medium); both are in the range, so it is borderline."])

E("green_roof",
  [V("CAT", "EnergyPlus Material:RoofVegetation default substrate rho 1100 x cp 1200 (Sailor & Hagos 2011)",
     1100, 1200),
   V("IESVE", "Cultivated peat soil 133 % moisture (moist organic growing medium)", 700, 3300)],
  [S("OKE87", "grass; agricultural crops", 0.16, 0.26),
   S("CAT", "extensive green roof ~0.25 (0.20-0.25)", 0.20, 0.25),
   S("CAT", "intensive roof gardens 0.15-0.22", 0.15, 0.22)],
  ("porous", False, "Growing media >=45 % porosity (FLL, catalogue)."),
  vnote=["Dry lightweight media would sit lower (not sourced). Water content dominates the value."])

E("gypsum_board", PLASTERBOARD_VHC,
  [SA("BEPAC", "Plaster", 0.30, 0.50),
   S("CAT", "paper-faced gypsum white 0.60-0.70 (attributed to ASHRAE ch.26 Table 2, an air-space table)", 0.60, 0.70)],
  ("porous", False, "Gypsum core, ~65 % open porosity (catalogue)."),
  vnote=[PLASTERBOARD_FLAG],
  snote=["Bare paper face; gypsum board is nearly always painted, and a painted face takes the paint's SR."])

E("gypsum_plaster_juss",
  [V("ANNEX14", "Gypsum plaster", 975, 840),
   V("ISO12524", "Gypsum plastering 1-2", (1000, 1300), 1000),
   V("ASHRAE21-33", "Gypsum", 1200, 1080),
   V("IESVE", "Gypsum Plastering", 1200, 837),
   V("BEPAC", "Gypsum plaster (Netherlands, S)", 1120, 960),
   V("BEPAC", "Gypsum plastering (Netherlands, S)", 1300, 840),
   V("BEPAC", "Plaster, with or without light granules, rho 800-1099 (NBN, T)", 949, 840),
   V("CAT", "Binici et al. 2014: traditional gypsum-earth plasters rho 850-1100 x cp 840", (850, 1100), 840,
     use=False, why="citation could not be found or verified (CBM 54 / doi 10.1016/j.conbuildmat.2013.12.046); if "
                    "accepted its 0.714 lower end would make this entry and the Stage 1 'plaster' group borderline"),
   V("ISO12524", "Gypsum insulating plaster", 600, 1000, use=False, why="lightweight-aggregate insulating plaster"),
   V("BEPAC", "Plaster with light granules, rho <800 (NBN, T)", 800, 840, use=False,
     why="lightweight-granule plaster")],
  [SA("BEPAC", "Plaster", 0.30, 0.50),
   S("CAT", "cream/off-white plaster 0.50-0.60", 0.50, 0.60)],
  ("porous", False, "Low-calcined gypsum, 25-40 % open porosity (catalogue)."),
  vnote=["Juss = traditional gypsum plaster; lightweight (perlite/vermiculite, light-granule) plasters excluded."])

E("hardwood_maple",
  [V("ASHRAE21-T1", "Maple (12 % MC)", (635, 700), WOOD_CP),
   V("EPLUS-HOF05", "Maple - 25mm", 671, 1630),
   V("ISO12524", "Timber 2 (hardwood)", 700, 1600),
   V("IESVE", "Hard Wood - WD11 (DOE-2)", 721, 1255),
   V("BEPAC", "Maple, oak and similar hard woods (ASHRAE, A)", 720, 1256),
   V("BEPAC", "Hard wood (Netherlands, S)", 800, 1880),
   V("FPL99", "Maple sugar / red / black / silver (12 % MC)", (500, 660), 1600, use=False,
     why="specific-gravity basis (ovendry weight), not density at 12 % MC")],
  [S("CAT", "LBNL Cool Walls light wood species ~0.45 (new 0.48, aged 0.35)", 0.35, 0.48)] + WOOD_SR,
  ("porous", False, "Diffuse-porous hardwood; varnish ignored (rule)."))

E("hardwood_oak",
  [V("ASHRAE21-T1", "Oak (12 % MC)", (660, 750), WOOD_CP),
   V("EPLUS-HOF05", "Oak - 25mm", 704, 1630),
   V("ISO12524", "Timber 2 (hardwood)", 700, 1600),
   V("IESVE", "Hard Wood - WD11 (DOE-2)", 721, 1255),
   V("BEPAC", "Maple, oak and similar hard woods (ASHRAE, A)", 720, 1256),
   V("BEPAC", "Hard wood, dry (NBN, T)", 700, 1880),
   V("BEPAC", "Hard wood (Netherlands, S)", 800, 1880),
   V("BEPAC", "Timber (India, I, at 50 C)", 720, 1680),
   V("ASHRAE21-33", "Oak, white", 750, 2390, use=False, why=WOOD_EXCL),
   V("IESVE", "Oak (Radial)", 700, 2390, use=False, why=WOOD_EXCL),
   V("BEPAC", "Oak, beech, ash, walnut, meranti, dry (SPPS)", 649, 2120, use=False, why=WOOD_EXCL)],
  [S("CAT", "medium wood ~0.30 (new 0.32, aged 0.25)", 0.25, 0.32)] + WOOD_SR,
  ("porous", False, "Ring-porous hardwood; varnish ignored (rule)."))

E("hempcrete",
  [V("CAT", "Collet & Pretot 2014 rho 291-336 x cp 1250-1557", (291, 336), (1250, 1557)),
   V("AAUREV", "Hemp lime 2", 300, 1560),
   V("AAUREV", "Hemp lime 1", 602.6, 1068),
   V("AAUREV", "Hemp insulation", 440, 1560)],
  [S("RA79", "tan / buff masonry 0.39-0.44 (analog)", 0.39, 0.44),
   S("CAT", "light tan-cream mineral surface 0.45", 0.45),
   SA("BEPAC", "Plaster (lime-rendered finish, analog)", 0.45, 0.65)],
  ("porous", False, "72-78 % total porosity (catalogue)."),
  snote=["No measured SR of bare hempcrete found; analogs."])

E("kawara_tile_japanese", CLAY_TILE_VHC + [V("CAT", "JIS A 5208 rho ~1900 x cp 840", 1900, 840)],
  [SA("BEPAC", "Clay tiles (purple, dark)", 0.81, 0.82),
   S("EPA08", "traditional clay or concrete tiles", 0.10, 0.30),
   S("CAT", "dark unglazed clay tile aged 0.15-0.25; kawara ~0.18", 0.15, 0.25)],
  ("porous", True, "JIS A 5208: <=12 % absorption (smoked ibushi tiles 11-13 %): semi-porous to porous."))

E("laterite_stone_block",
  [V("CAT", "IS 3620 rho 1600-2000 x ASHRAE porous-limestone cp ~840", (1600, 2000), 840),
   V("ISO12524", "light sedimentary rock / porous lava", (1500, 1600), 1000)],
  [S("OKE87", "stone", 0.20, 0.35),
   SA("ETB", "Sandstone, red", 0.73),
   S("CAT", "deep-red mineral surface 0.18-0.28", 0.18, 0.28)],
  ("porous", False, "28-42 % open porosity (catalogue)."))

E("lime_surkhi_plaster", LIME_MORTAR_VHC + [
    V("CAT", "Assael et al. 2010 rho 1700-1850 x Cerny et al. 2014 cp ~900", (1700, 1850), 900)],
  [SA("BEPAC", "Plaster", 0.30, 0.50),
   S("CAT", "pale-pink mineral plaster 0.45-0.60", 0.45, 0.60)],
  ("semi-porous", True, "Open porosity 18-28 % (catalogue keys semi-porous; plaster_lime at ~30 % is keyed porous)."))

E("lime_wash", LIME_MORTAR_VHC + [V("CAT", "ISO 10456 lime plaster rho 1600 x cp 1000 (bulk of the coat)", 1600, 1000)],
  [S("OKE87", "whitewash", 0.50, 0.90),
   S("CAT", "fresh white lime 0.75; Santamouris lime-wash 0.70-0.85", 0.70, 0.85)],
  ("porous", False, "Carbonated lime, 30-50 % residual microporosity. Coating entry: removed from every final enum and "
                    "never scored; the class is the coat material's."),
  vnote=["COATING ENTRY (removed from final enums, not scored): range of the lime material itself, as the catalogue's "
         "bulk value."])

E("mdf",
  [V("ISO12524", "Fiberboard 3-4 (600-800 kg/m3)", (600, 800), 1700),
   V("ASHRAE21-T1", "Hardboard, medium density", 800, 1300),
   V("BEPAC", "Hardboard, medium density siding (DOE-2, D)", 640, 1172),
   V("BEPAC", "Hardboard, medium density (ESP, E)", 600, 2000, use=False, why=WOOD_EXCL),
   V("CAT", "ASHRAE 'Particleboard, medium density' 801 x 1178 (ASHRAE 2021 prints cp 1.30)", 801, 1178),
   V("ISO12524", "Fiberboard 1-2 (250-400 kg/m3)", (250, 400), 1700, use=False,
     why="low-density softboard, not MDF")],
  [S("CAT", "light-brown engineered wood ~0.40 (0.30-0.42)", 0.30, 0.42)],
  ("porous", False, "Fibre web with 30-45 % voids (catalogue)."),
  snote=["Industry values only (catalogue); MDF is nearly always painted or laminated."])

E("metal_roofing_copper",
  [V("ISO12524", "copper", 8900, 380),
   V("ASHRAE21-33", "Copper (electrolytic)", 8910, 390),
   V("ANNEX14", "Copper 1-2", (8300, 8900), 390),
   V("IESVE", "Copper", 8900, 418),
   V("BEPAC", "Copper (Netherlands, S)", 9000, 390)],
  [SA("BEPAC", "Copper (polished) 0.18-0.50; (dull) 0.40-0.65", 0.18, 0.65),
   SA("ETB", "Copper, polished 0.18; tarnished 0.64", 0.18, 0.64),
   S("CAT", "new polished copper 0.74; green patina 0.35", 0.35, 0.74)],
  ("non-porous", False, "Copper sheet."))

E("metal_roofing_galvanized", STEEL_VHC,
  [SA("BEPAC", "Iron, galvanised (new) 0.64-0.66; (aged/very dirty) 0.89-0.92", 0.64, 0.92),
   SA("ETB", "Iron, galvanized new 0.64; dirty 0.92", 0.64, 0.92),
   S("WG66", "Bright galvanized iron", 0.35),
   S("CAT", "ORNL/CRRC galvanized steel new 0.61; weathered 0.30", 0.30, 0.61)],
  ("non-porous", False, "Hot-dip galvanised steel."))

E("metal_roofing_zinc",
  [V("ISO12524", "zinc", 7200, 380),
   V("ASHRAE21-33", "Zinc, cast / hot-rolled", 7130, 390),
   V("ANNEX14", "Zinc", 7000, 390),
   V("BEPAC", "Zinc (Netherlands, S)", 7200, 390)],
  [SA("BEPAC", "Zinc (polished)", 0.55),
   S("CAT", "VMZINC / Rheinzink pre-weathered zinc 0.15-0.25", 0.15, 0.25)],
  ("non-porous", False, "Rolled titanium-zinc."))

E("mineral_wool_stone_wool",
  [V("ASHRAE21-T1", "Rock and slag wool batts (cp 0.8)", (32, 45), 800),
   V("ASHRAE21-T1", "Rock wool board, floors/walls/roofing", (64, 180), 800),
   V("LANGMANS", "Mineral wool (perpendicular to fibres) 2", 18.3, 840),
   V("AAUREV", "Mineral wool DELPHIN 644 ... 649", (37, 195), 840),
   V("CAT", "EN 13162 stone wool rho 40 x cp 840", 40, 840)],
  [S("CAT", "light-cream/yellow-gray fibrous mineral 0.65-0.75", 0.65, 0.75)],
  ("porous", False, "95-98 % open porosity."),
  snote=["Catalogue values only; no open measured source found."])

E("mud_plaster_earthen",
  [V("CAT", "Hall & Allinson 2010 rho 1400-1700 x cp 900-1000", (1400, 1700), (900, 1000)),
   V("BEPAC", "Earth, common (ESP, E)", 1460, 879)],
  [S("OKE87", "soils", 0.05, 0.40, use=False, why="includes dark wet soils"),
   S("CAT", "earth-tone mineral finish 0.28-0.40", 0.28, 0.40),
   S("RA79", "Desert soil, natural", 0.29),
   S("OKE87", "desert", 0.20, 0.45, use=False, why="sand surfaces")],
  ("porous", False, "25-38 % porosity (catalogue)."))

E("mudbrick_mesopotamian",
  [V("CAT", "Dabaieh et al. 2020 rho 1650-1900 x Parra-Saldivar & Batty cp 900-1200", (1650, 1900), (900, 1200)),
   V("BEPAC", "Brick, mud (India, I, at 50 C)", 1731, 880)],
  [S("CAT", "light earth-tone 0.35; earthen finish 0.30-0.45", 0.30, 0.45),
   S("OKE87", "desert", 0.20, 0.45, use=False, why="sand surfaces"),
   S("RA79", "Desert soil, natural", 0.29)],
  ("porous", False, "28-38 % total porosity (catalogue)."))

E("natural_linoleum",
  [V("BEPAC", "Linoleum (NBN, T; Netherlands, S)", 1200, 1470),
   V("BEPAC", "Linoleum tile (DOE-2, D)", 1730, 1256),
   V("CAT", "ASHRAE 'Linoleum' (Kumaran 2002) rho ~1200 x cp ~1590", 1200, 1590),
   V("CAT", "WUFI 'Linoleum' rho 1180-1250 x cp 1500-1600", (1180, 1250), (1500, 1600))],
  [SA("ETB", "Linoleum, red-brown", 0.84),
   S("CAT", "Forbo LRV ~0.35 (proxy)", 0.35)],
  ("semi-porous", False, "Oxidised linseed oil + cork/wood flour, 3-8 % open porosity (catalogue)."))

for _p in ("paint_matte", "paint_semigloss"):
    E(_p, PLASTERBOARD_VHC,
      PAINT_SR + [S("CAT", "white acrylic / alkyd paint (LBNL pigment db, CRRC)", 0.70, 0.85)],
      ("porous", True, "Coating entry (removed from final enums, never scored). Rule: coatings are ignored, so the class "
                       "is the substrate's; the catalogue's substrate basis for this entry is gypsum board (porous). "
                       "The film itself is semi-porous (catalogue)."),
      vnote=["COATING ENTRY (removed from final enums, not scored): the catalogue stores the substrate's value "
             "(gypsum board), so the range is the gypsum-board range. " + PLASTERBOARD_FLAG],
      snote=["Colour-dependent: the full published span for paints (black to white)."])

E("painted_concrete_exterior", CONCRETE_VHC,
  PAINT_SR + [S("CAT", "CRRC white elastomeric/acrylic coatings 0.80-0.87", 0.70, 0.87)],
  ("semi-porous", True, "Rule: the concrete, not the paint film (the catalogue's class described the film over "
                        "masked concrete). Concrete: semi-porous (catalogue) or porous (review)."),
  snote=["The visible surface is the paint, so SR is the paint's (colour-dependent)."])

E("painted_metal_exterior", STEEL_VHC + ALUMINIUM_VHC,
  [S("EPA08", "ENERGY STAR steep-slope metal roofing, initial", 0.20, 0.90),
   SA("ETB", "Steel, vitreous enameled green 0.76 / blue 0.80 / dark red 0.81", 0.76, 0.81),
   S("CAT", "CRRC factory-painted metal panels 0.30 (dark bronze) - 0.70 (white)", 0.30, 0.70)],
  ("non-porous", False, "Steel or aluminium sheet; coating ignored."),
  vnote=["Steel and aluminium panels are both included; every value is high."])

E("palm_thatch",
  [V("CAT", "Noor et al. 2013 Nypa frond rho 80-120 x cp ~1300", (80, 120), 1300),
   V("ASHRAE21-T1", "Straw thatch 240 / Reed thatch 270 (CIBSE 2006; no cp) x straw-board cp 1300-2100 "
                    "(BEPAC India / Netherlands)", (240, 270), (1300, 2100))],
  [S("CAT", "dry vegetative surfaces 0.15-0.22; new thatch up to ~0.35", 0.15, 0.35)],
  ("porous", False, "Layered fronds, >50 % voids."),
  vnote=["ASHRAE gives thatch densities without cp; the cp range is taken from BEPAC straw-board rows."])

E("plaster_cement",
  [V("ASHRAE21-T1", "Cement plaster, sand aggregate", 1860, 840),
   V("EPLUS-HOF05", "F07 25mm stucco", 1856, 840),
   V("EPLUS-HOF05", "Concrete: Cement/lime - mortar - and stucco", (1280, 1920), 900),
   V("IESVE", "Cement Plaster", 1860, 800),
   V("IESVE", "Cement Mortar - CM01 (DOE-2)", 1858, 837),
   V("IESVE", "Granolithic Render/Screed", 2085, 837),
   V("BEPAC", "Cement plaster (Netherlands, S)", (1762, 1900), 840),
   V("BEPAC", "Rendering 1-8 % m.c. (ESP, E)", (1329, 1431), 1000),
   V("IESVE", "External Rendering (CIBSE)", 1300, 1000),
   V("IESVE", "Stucco - HF-A1", 2659, 837, use=False,
     why="density inconsistent with the DOE-2 stucco record (116 lb/ft3 = 1858 kg/m3); transcription error")],
  [SA("BEPAC", "Cement mortar, screed 0.73; Plaster 0.30-0.50", 0.30, 0.73),
   S("CAT", "Doulos et al. 2004: gray cement render ~0.35; white cement render ~0.60", 0.30, 0.60)],
  ("semi-porous", True, "Cement stucco: WUFI 0.24-0.30 m3/m3 open porosity (catalogue), capillary-active; semi-porous "
                        "or porous."))

E("plaster_lime", LIME_MORTAR_VHC + [
    V("CAT", "ASHRAE 'Sand/cement/lime plaster, conditioned' 1440 (CIBSE 2006) x cp 840", 1440, 840)],
  [SA("BEPAC", "Plaster", 0.30, 0.50),
   S("OKE87", "whitewash", 0.50, 0.90),
   S("CAT", "Santamouris white lime render 0.70-0.85 (new 0.82, aged 0.65)", 0.65, 0.85)],
  ("porous", False, "Lime plaster, ~30 % capillary porosity."))

E("polished_granite_chinese",
  [V("EPLUS-HOF05", "Calcitic - dolomitic - limestone - marble - and granite 2560 / 2880", (2560, 2880), 790),
   V("ISO12524", "granite", 2600, 1000),
   V("ANNEX14", "granite 1-3", (2700, 3000), 840),
   V("IESVE", "Granite (Red)", 2650, 900),
   V("BEPAC", "Granite (NBN 2875; SPPS 2750; Netherlands 3000)", (2750, 3000), 840)],
  [SA("BEPAC", "Stone, Granite (red)", 0.55),
   S("CAT", "Doulos et al. 2004: G654 dark 0.08-0.15; G603 light 0.28-0.45", 0.08, 0.45)],
  ("non-porous", False, "EN 13755 / ASTM C97: 0.1-0.4 % absorption."))

E("polished_sealed_concrete_floor", CONCRETE_VHC,
  [S("RA79", "Concrete slab, grey, smooth", 0.36),
   S("OKE87", "concrete", 0.10, 0.35),
   S("CAT", "Levinson et al. 2011 Cool Floors: polished light-gray 0.45-0.55; white-cement 0.65-0.72", 0.45, 0.72)],
  ("semi-porous", True, "CHANGED from non-porous: rule 'sealed or polished concrete = the concrete, not the sealer'; "
                        "the catalogue's class described the densifier/sealer. Concrete: semi-porous (catalogue) or "
                        "porous (review)."))

E("rammed_earth",
  [V("CAT", "Stefan et al. 2023 rho 1490-2150 x cp 701-999", (1490, 2150), (701, 999)),
   V("BEPAC", "Earth, common (ESP, E)", 1460, 879)],
  [S("CAT", "Levinson & Akbari 2002 red-brown mineral soils 0.20-0.35", 0.20, 0.35),
   S("RA79", "Desert soil, natural", 0.29)],
  ("porous", False, "23-40 % open porosity (catalogue)."))

E("rubber_flooring",
  [V("ISO12524", "Rubber / hard rubber", 1200, 1400),
   V("ISO12524", "EPDM", 1150, 1000),
   V("ASHRAE21-33", "Rubber, vulcanized, soft", 1100, 2000),
   V("BEPAC", "Rubber (NBN, T)", 1500, 1470),
   V("BEPAC", "Rubber, rho 1200-1500 (Netherlands, S)", 1350, 1470),
   V("BEPAC", "Rubber tiles (ESP, E)", 1600, 2000),
   V("CAT", "ASHRAE 'Rubber tile, 1.0 in.' 1906 x cp ~1382", 1906, 1382)],
  [SA("ETB", "Soft rubber, gray", 0.65),
   S("CAT", "CRRC dark EPDM 0.06-0.10", 0.06, 0.10)],
  ("non-porous", False, "Vulcanised rubber, <2 % porosity."))

E("shoji_screen_washi",
  [V("ASHRAE21-T1", "Laminated paperboard", 480, 1380),
   V("ASHRAE21-T1", "Homogeneous board from repulped paper", 480, 1170),
   V("ASHRAE21-33", "Paper", 930, 1300),
   V("ASHRAE21-T1", "Western red cedar / Spruce (lattice frame)", (350, 400), WOOD_CP),
   VD("CAT", "area-weighted panel: 15 % softwood frame + 85 % paper", 0.45, use=False,
     why="area-weighted assembly value, not a material value")],
  [S("CAT", "Kamata & Kuwasawa 2014 washi hemispherical reflectance 0.55-0.65", 0.55, 0.65),
   SA("BEPAC", "Paper (white, bond)", 0.25, 0.28)],
  ("porous", False, "Washi paper and softwood frame are both absorbent."),
  vnote=["FLAG: catalogue value 0.45 is an area-weighted assembly; the materials are paper (washi; no density source "
         "found, paperboard rows used) and a softwood frame. Both bands are reachable."])

E("softwood_pine",
  [V("ASHRAE21-T1", "Southern pine 570-660; Southern yellow pine 500; Eastern white pine 400", (400, 660), WOOD_CP),
   V("EPLUS-HOF05", "Southern Pine - 25mm", 615, 1630),
   V("EPLUS-HOF05", "Softwood - 25mm", 496, 1630),
   V("ISO12524", "Timber 1 (softwood)", 500, 1600),
   V("BR443", "timber/softwood typical density 500 x BR443 timber cp", 500, 1600),
   V("BEPAC", "Fir, pine etc. (ASHRAE, A) / Softwood (DOE-2, D)", 512, 1382),
   V("BEPAC", "Resinous wood, dry (NBN, T)", 525, 1880),
   V("BEPAC", "Softwood (Netherlands, S)", 550, 1880),
   V("BEPAC", "Softwood (ESP, E)", 630, 2760, use=False, why=WOOD_EXCL),
   V("BEPAC", "Pine, fir / Pitchpine (SPPS)", (424, 649), (2120, 3920), use=False, why=WOOD_EXCL)],
  [S("CAT", "Santamouris: unfinished pine ~0.40 (new 0.42, aged 0.30)", 0.30, 0.42)] + WOOD_SR,
  ("porous", False, "Softwood with resin canals, ~65 % voids (catalogue)."))

E("softwood_spruce",
  [V("ASHRAE21-T1", "Spruce 400; Hem/fir, spruce/pine/fir 390-500", (390, 500), WOOD_CP),
   V("EPLUS-HOF05", "Hem-Fir - Spruce-Pine-Fir - 25mm", 447, 1630),
   V("FPL99", "Spruce black / red / sitka / engelmann / white, 12 % humidity", (370, 430), 1600)],
  [S("CAT", "light softwood ~0.45 (new 0.48, aged 0.32)", 0.32, 0.48)] + WOOD_SR,
  ("porous", False, "~73 % voids (catalogue)."))

E("soil_earth", SOIL_VHC + [V("CAT", "moist soil at 25 % gravimetric water", 1, 2.4e6)], SOIL_SR,
  ("porous", False, "Natural soils 35-55 % total porosity."),
  vnote=["Water content dominates: dry mineral soils are medium, moist soils high. Volcanic andosols (catalogue "
         "region note, ~0.6) were not sourced."])

E("stabilised_earth_tile",
  [V("CAT", "Morel et al. 2007 rho 1800-2000 x cp ~860", (1800, 2000), 860)],
  [S("CAT", "light earth-tone masonry 0.32-0.45", 0.32, 0.45),
   S("RA79", "tan / buff slump block 0.39-0.43", 0.39, 0.43)],
  ("porous", False, "20-30 % porosity at 5-8 % cement (catalogue)."),
  vnote=["Only the catalogue's source."])

E("stainless_steel",
  [V("ISO12524", "stainless steel", 7900, 460),
   V("BEPAC", "Stainless steel, 5-20 % Ni (SPPS)", (7850, 8000), 480),
   V("INC", "Stainless steel AISI 304", 7900, 477),
   V("INC", "Stainless steel AISI 316", 8238, 468),
   V("CAT", "304 stainless rho 7900 x cp ~500 (attributed to ASHRAE ch.33 Table 3, which has no stainless row)",
     7900, 500)],
  [SA("BEPAC", "Steel (unoxidised/polished/stainless)", 0.20),
   S("CAT", "brushed stainless 0.50-0.60 (attributed to ASHRAE ch.26 Table 2, an air-space table)", 0.50, 0.60)],
  ("non-porous", False, "Austenitic stainless steel."))

E("steel_structural", STEEL_VHC,
  [SA("BEPAC", "Iron (polished/bright) 0.40-0.65; heavily rusted 0.737", 0.40, 0.737),
   SA("ETB", "Steel, vitreous enameled green / blue / dark red", 0.76, 0.81),
   S("CAT", "painted steel ~0.35; unpainted weathered mill scale 0.15-0.25", 0.15, 0.35)],
  ("non-porous", False, "Dense steel."))

E("stone_basalt_volcanic_mena",
  [V("ISO12524", "basalt", 2850, 1000),
   V("BEPAC", "Basalt (NBN 2875; SPPS 2900; Netherlands 3000)", (2875, 3000), 840),
   V("CAT", "ASHRAE 'Basalt, glass, mica' rho 2940 x cp 840", 2940, 840),
   V("ISO12524", "porous lava", 1600, 1000, use=False, why="vesicular lava, not the dense basalt ashlar described")],
  [SA("BEPAC", "Stone, Slate (dark stone analog)", 0.79, 0.93),
   S("CAT", "very dark stone 0.05-0.12", 0.05, 0.12)],
  ("non-porous", False, "Dense basalt, <2 % total porosity."),
  snote=["No measured SR of basalt found; dark-stone analog and catalogue values."])

E("stone_coral_cut",
  [V("CAT", "Farid et al. 2020 rho 1200-1600 x ASHRAE limestone cp 840", (1200, 1600), 840),
   V("ISO12524", "light sedimentary rock", 1500, 1000),
   V("ISO12524", "extra soft limestone", 1600, 1000),
   V("ASHRAE21-33", "Limestone (1650 kg/m3)", 1650, 909)],
  [SA("BEPAC", "Stone, Limestone", 0.33, 0.53),
   SA("ETB", "Limestone, light", 0.35),
   S("CAT", "cream/pale limestone 0.45-0.55", 0.45, 0.55)],
  ("porous", False, "35-55 % porosity (catalogue)."))

E("stone_flagstone",
  [V("ISO12524", "silica sandstone", 2600, 1000),
   V("EPLUS-HOF05", "Quartzitic and sandstone 1920-2880", (1920, 2880), 790),
   V("IESVE", "Sandstone", 2200, 712),
   V("BEPAC", "Sandstone, rho 2000-2300 (SBR, SPPS, Netherlands)", 2150, 840),
   V("ANNEX14", "hard stone 2-3", (2200, 2350), 840),
   V("CAT", "EnergyPlus 'Quartzitic and sandstone 2240' (catalogue reads cp 840; the dataset has 790)", 2240, 840)],
  [S("OKE87", "stone", 0.20, 0.35),
   SA("BEPAC", "Stone, Sandstone", 0.54, 0.76),
   SA("ETB", "Sandstone, light grey 0.62; red 0.73", 0.62, 0.73),
   S("CAT", "LBNL sandstone/flagstone 0.25-0.35", 0.25, 0.35)],
  ("porous", True, "Sandstone/limestone flags 10-25 % (catalogue); York stone ~8 % (semi-porous)."))

E("stone_granite",
  [V("EPLUS-HOF05", "Calcitic - dolomitic - limestone - marble - and granite 2560 / 2880", (2560, 2880), 790),
   V("ISO12524", "granite", 2600, 1000),
   V("ANNEX14", "granite 1-3", (2700, 3000), 840),
   V("IESVE", "Granite (Red)", 2650, 900),
   V("BEPAC", "Granite (NBN 2875; SPPS 2750; Netherlands 3000)", (2750, 3000), 840)],
  [SA("BEPAC", "Stone, Granite (red)", 0.55),
   SA("ETB", "Granite, reddish", 0.55),
   S("CAT", "polished gray granite ~0.20; flamed/honed 0.25-0.30", 0.20, 0.30)],
  ("non-porous", False, "USGS 0.4-1.5 % effective porosity; ASTM C97 <=0.4 % absorption."))

E("stone_limestone",
  [V("ISO12524", "extra soft ... extra hard limestone", (1600, 2600), 1000),
   V("ASHRAE21-T1", "Limestone (Kumaran 2002)", (2400, 2600), 840),
   V("ASHRAE21-33", "Limestone", 1650, 909),
   V("EPLUS-HOF05", "Calcitic - dolomitic - limestone - marble - and granite 1600-2880", (1600, 2880), 790),
   V("BEPAC", "Limestone (ESP, E)", 2180, 720),
   V("BEPAC", "Limestone (Netherlands, S)", 2750, 840)],
  [SA("BEPAC", "Stone, Limestone", 0.33, 0.53),
   SA("ETB", "Limestone, light 0.35; dark 0.50", 0.35, 0.50),
   S("CAT", "Indiana limestone ~0.43 (new 0.45, aged 0.35)", 0.35, 0.45)],
  ("semi-porous", True, "5-25 % porosity by density class (catalogue): soft limestones porous, Kota-type non-porous."))

E("stone_marble",
  [V("EPLUS-HOF05", "Calcitic - dolomitic - limestone - marble - and granite 2560 / 2880", (2560, 2880), 790),
   V("ASHRAE21-33", "Marble", 2600, 880),
   V("ISO12524", "marble", 2800, 1000),
   V("ANNEX14", "marble", 2750, 840),
   V("IESVE", "Marble (White)", 2600, 802),
   V("BEPAC", "Marble (Netherlands, S)", 2750, 840)],
  [SA("BEPAC", "Stone, Marble", 0.44, 0.592),
   SA("ETB", "Marble, white 0.44; dark 0.66", 0.44, 0.66),
   S("CAT", "Doulos et al. 2004 polished white marble ~0.55 (aged 0.45)", 0.45, 0.55)],
  ("non-porous", False, "ASTM C503: <=0.20 % absorption."))

E("stone_slate",
  [V("ISO12524", "slate", 2400, 1000),
   V("IESVE", "Slate Tiles", 2700, 753),
   V("IESVE", "Slate - SL01 (DOE-2)", 1602, 1464),
   V("BEPAC", "Slate (India, I, at 50 C)", 2750, 840),
   V("EPLUS-HOF05", "F14 Slate or tile", 1920, 1260),
   VD("OKE87", "slate (2690 kg/m3), heat capacity", 2.06),
   V("CAT", "solid slate rho 2770 x cp 760 (attributed to ASHRAE ch.33 Table 3, which has no slate row)", 2770, 760)],
  [S("OKE87", "slate", 0.10),
   SA("BEPAC", "Stone, Slate", 0.79, 0.93),
   SA("ETB", "Slate, blue grey", 0.87),
   S("CAT", "dark slate 0.08-0.15", 0.08, 0.15)],
  ("non-porous", False, "ASTM C121/C629: 0.25-0.45 % absorption."))

E("straw_bale",
  [V("CAT", "Tlaiji et al. 2022 rho 80-120 x cp 1500-1800", (80, 120), (1500, 1800))],
  [S("CAT", "fresh lime plaster on straw bale 0.50-0.65", 0.50, 0.65),
   S("CAT", "dry vegetative matter 0.15-0.35 (catalogue thatch)", 0.15, 0.35)],
  ("porous", False, "~90 % inter-stem voids."),
  vnote=["Only the catalogue's source (Johra 2021 lists bale densities 63-150 kg/m3 without cp)."],
  snote=["Bare straw to the lime render the catalogue describes."])

E("tadelakt", LIME_MORTAR_VHC + [
    V("CAT", "Lanas & Alvarez 2003 rho ~1820 x Assael et al. 2010 cp ~900", 1820, 900)],
  [S("CAT", "burnished lime: light ~0.62, ochre ~0.35, deep red ~0.22", 0.22, 0.62)],
  ("semi-porous", True, "CHANGED from non-porous: the burnish and olive-oil soap (calcium stearate) are a surface "
                        "seal, which the rule ignores; the bulk lime matrix has 15-22 % porosity (catalogue). Lime "
                        "plaster is also keyed porous."))

E("tatami_mat",
  [V("CAT", "Tanaka et al. 2006 composite rho*cp 0.30-0.38; straw-core doko rho 130-170 x cp 2250",
     (130, 170), 2250)],
  [S("CAT", "pale cellulosic surface 0.45; weathered ~0.30", 0.30, 0.45)],
  ("porous", False, "Compressed rice straw, 65-78 % voids."),
  vnote=["Only the catalogue's sources."])

E("terrazzo_floor",
  [V("EPLUS-HOF05", "F18 Terrazzo", 2560, 790),
   V("IESVE", "Terrazzo - TZ01 (DOE-2)", 2243, 837),
   V("CAT", "typical installed rho ~2200 x cp ~800 (ASHRAE 2021 prints terrazzo cp 0.80)", 2200, 800),
   V("CAT", "70 % aggregate + 30 % cement: rho ~2350 x cp ~810", 2350, 810)],
  [SA("BEPAC", "Stone, Marble (chips)", 0.44, 0.592),
   SA("ETB", "Marble, white 0.44; dark 0.66", 0.44, 0.66),
   S("CAT", "LBNL Cool Floors polished terrazzo 0.50-0.65", 0.50, 0.65)],
  ("semi-porous", True, "CHANGED from non-porous: the catalogue's class described the polish and sealer; the bulk "
                        "cement-matrix terrazzo absorbs like concrete (semi-porous); epoxy-matrix terrazzo is "
                        "non-porous."))

E("thatch",
  [V("CAT", "Dimitrijeva-Kajaca & Iljins 2011 rho 150-250 x cp ~1400", (150, 250), 1400),
   V("ASHRAE21-T1", "Straw thatch 240 / Reed thatch 270 (CIBSE 2006; no cp) x straw-board cp 1300-2100 "
                    "(BEPAC India / Netherlands)", (240, 270), (1300, 2100)),
   V("BEPAC", "Straw thatch (ESP, E)", 240, 180, use=False, why="cp 180 J/(kg K) is an evident misprint")],
  [S("CAT", "dry vegetative matter: new golden ~0.35, weathered 0.15-0.20", 0.15, 0.35)],
  ("porous", False, "~85 % inter-stem voids."))

E("thermally_modified_wood",
  [V("CAT", "Borrega & Karenlampi 2008 post-treatment rho 380-450 x FPL10 Table 4-8 cp 1.4 (5 % MC) - "
            "1.6 (12 % MC)", (380, 450), (1400, 1600)),
   V("CAT", "catalogue representative rho 400 x cp 1550", 400, 1550)],
  [S("CAT", "dark-medium brown wood 0.15-0.28", 0.15, 0.28)],
  ("semi-porous", True, "Thermal modification lowers uptake (6-12 % by mass, catalogue); untreated softwood is porous."),
  vnote=["Thermally modified wood equilibrates at ~4-7 % MC, hence cp 1.4-1.6. The upper end reaches 0.72 exactly; "
         "the borderline status rests on the catalogue's cited density."])

E("timber_decking",
  [V("ASHRAE21-T1", "Western red cedar 350; California redwood 390-450", (350, 450), WOOD_CP),
   V("ASHRAE21-T1", "Southern pine (pressure-treated decking species)", (570, 660), WOOD_CP),
   V("CAT", "Southern yellow pine 497 x cp 1633", 497, 1633)],
  [S("CAT", "new treated pine ~0.40; weathered decking ~0.25", 0.25, 0.40)] + WOOD_SR,
  ("porous", False, "Softwood decking boards."),
  vnote=["Decking species named by the catalogue (pine, cedar, redwood); tropical hardwood decks have their own entries."])

E("tropical_hardwood_ipe",
  [V("FPL10", "Ipe average density 1,025 kg/m3 at 12 % MC (ch. 2) x Table 4-8 cp", 1025, WOOD_CP),
   V("FPL10", "Ipe basic SG 0.92 (Table 5-3b) -> SG 1.078 at 12 % MC (Eq. 4-11) -> 1,207 kg/m3 x Table 4-8 cp",
     1207, WOOD_CP),
   V("CAT", "rho 1070 x cp 1700 (attributed to FPL 'Table 4-3a', which does not tabulate density)", 1070, 1700)],
  [S("CAT", "dark wood 0.15-0.22 (Doulos et al. 2004)", 0.15, 0.22)],
  ("non-porous", True, "FPL10: 'The heartwood is impermeable' (ipe); wood is otherwise keyed porous."),
  vnote=["FPL's own two figures (1,025 average vs 1,207 from SG 0.92) bracket the density; the dense end is high."])

E("tropical_hardwood_merbau",
  [V("FPL10", "Merbau ~800 kg/m3 at 12 % MC (ch. 2; basic SG 0.64 gives 798 by Eq. 4-11) x Table 4-8 cp",
     800, WOOD_CP),
   V("CAT", "Intsia bijuga rho 800-900 x cp 1700", (800, 900), 1700)],
  [S("CAT", "dark-medium wood 0.18-0.26", 0.18, 0.26)],
  ("semi-porous", True, "Dense tropical hardwood, 8-12 % 24 h absorption (catalogue); wood is otherwise keyed porous."))

E("tropical_hardwood_teak",
  [V("FPL10", "Teak basic SG 0.55 (Table 5-3b) -> ~675 kg/m3 at 12 % MC (Eq. 4-11) x Table 4-8 cp", 675, WOOD_CP),
   V("CAT", "Tectona grandis rho 630-720 x cp 1630", (630, 720), 1630)],
  [S("CAT", "medium-tone wood 0.30-0.40", 0.30, 0.40),
   S("WG66", "Wood (freshly planed)", 0.40)],
  ("semi-porous", True, "Oily, low-absorption hardwood, 6-9 % 24 h absorption (catalogue); wood is otherwise porous."))

E("uk_dense_engineering_brick",
  [V("ASHRAE21-T1", "Brick, fired clay 2240-2400", (2240, 2400), 800),
   V("EPLUS-HOF05", "Brick - fired clay 2240-2400 kg/m3", (2240, 2400), 790),
   V("ANNEX14", "heavy brick", 2100, 840),
   V("CAT", "CIBSE Guide A dense clay brick rho 2100 x cp 800", 2100, 800),
   V("CAT", "Hammond & Jones ICE rho 2050-2400 x cp 800", (2050, 2400), 800)],
  [SA("ETB", "Brick, blue", 0.89),
   SA("BEPAC", "Brick (dark)", 0.63, 0.89),
   S("CAT", "Staffordshire blue ~0.08; Accrington red ~0.22", 0.08, 0.22)],
  ("semi-porous", True, "CHANGED from non-porous: BS 3921 Class A allows up to 4.5 % absorption (~9 % open porosity by "
                        "volume, catalogue), so the body is not impermeable; the 'engineering-brick convention' "
                        "(damp-proof-course use) keeps non-porous credible."))

E("vinyl_lvt_linoleum",
  [V("ISO12524", "Plastic (floor covering)", 1700, 1400),
   V("ISO12524", "PVC 1", 1390, 900),
   V("BEPAC", "PVC tiles (NBN, T)", 1200, 1470),
   V("BEPAC", "Linoleum (NBN, T; Netherlands, S)", 1200, 1470),
   V("BEPAC", "Linoleum tile (DOE-2, D)", 1730, 1256),
   V("CAT", "ASHRAE 'Linoleum/cork tile, 1/4 in.' 465 kg/m3 x cp ~1593", 465, 1593, use=False,
     why="a cork-based tile density; vinyl, LVT and linoleum are 1200-2000 kg/m3")],
  [SA("ETB", "Linoleum, red-brown", 0.84),
   S("CAT", "IES resilient flooring luminous reflectance ~0.25 (proxy)", 0.20, 0.28),
   S("CAT", "Forbo linoleum LRV ~0.35 (proxy)", 0.35)],
  ("semi-porous", True, "Sheet vinyl / LVT <1 % (non-porous); linoleum 5-10 % (semi-porous) (catalogue)."),
  vnote=["FLAG: catalogue value 0.741 comes from ASHRAE's 'Linoleum/cork tile' row (465 kg/m3), which is not "
         "representative of vinyl, LVT or linoleum (1200-2000 kg/m3); the catalogue value lies outside the range."])

E("vinyl_siding",
  [V("ISO12524", "PVC 1-2", (1390, 1500), (900, 960)),
   V("BEPAC", "PVC (ESP, E)", 1379, 1004),
   V("ANNEX14", "PVC slab", 1200, 1470),
   V("CAT", "PVC rho 1380 x cp 900 (attributed to ASHRAE 2021 ch.26 Table 1, which has no PVC row)", 1380, 900)],
  [S("CAT", "CRRC vinyl siding: white 0.68-0.78, tan 0.30-0.45, dark 0.08-0.18", 0.08, 0.78)],
  ("non-porous", False, "Extruded PVC."))

E("volcanic_pumice_concrete",
  [V("ASHRAE21-T1", "Low-mass aggregate concretes (expanded shale ... pumice) 960-1600", (960, 1600), 840),
   V("EPLUS-HOF05", "Concrete: expanded shale - clay - slate - slags - cinders - pumice 960-1920", (960, 1920), 840),
   V("CAT", "ISO 10456 lightweight aggregate concrete rho 800-1800 x cp 1000", (800, 1800), 1000),
   V("EPLUS-HOF05", "... pumice 640 kg/m3", 640, 840, use=False, why="insulating grade, not the structural pumice "
                                                                     "concrete described")],
  [S("CAT", "Levinson et al. 2010 light-gray concrete 0.30-0.45", 0.30, 0.45),
   S("OKE87", "concrete", 0.10, 0.35, use=False, why="normal-weight concrete")],
  ("porous", False, "22-38 % total porosity plus vesicular pumice (catalogue)."))

E("water_surface",
  [V("ASHRAE21-33", "Water (Table 2, liquids) at 20 C: 998.20 kg/m3 x 4180", 998.2, 4180),
   V("CAT", "ASHRAE water at 25 C 997 x 4186", 997, 4186)],
  [S("OKE87", "water, small zenith angle", 0.03, 0.10)],
  ("non-porous", False, "Bulk liquid: 'non-porous' only by the catalogue's convention; porosity is not meaningful for "
                        "water (recommend unscored)."),
  vnote=["Two values (20 C and 25 C); liquid water's rho*cp varies by under 1 % between 0 and 40 C."])

E("wood_fiber_insulation_board",
  [V("AAUREV", "Wood fiber AiF Insulation Board (lowest product value listed)", 140, 1400),
   V("AAUREV", "Wood fiber Steico Insulation Board 314", 168, 1700),
   V("AAUREV", "Wood fiber PAVATEX Insulation Board 271", 200, 2000),
   V("AAUREV", "Wood fiber PAVATEX Insulation Board 272", 300, 1880),
   V("AAUREV", "Wood fiber ISOVER Insulation Board 2", 320, 1880),
   V("AAUREV", "Wood fiber AGEPAN UDP N+F (highest product value listed)", 289, 2100),
   V("ISO12524", "Fiberboard 1 (250 kg/m3)", 250, 1700),
   V("ASHRAE21-T1", "Sheathing / nail-base board (vegetable fibre) 290-400", (290, 400), 1300),
   V("CAT", "Latif et al. 2014 rho 200 x cp 2100", 200, 2100)],
  [S("CAT", "natural tan/beige cellulose-fibre surface 0.30-0.45", 0.30, 0.45)],
  ("porous", False, ">85 % open porosity."))

E("woven_bamboo_panel",
  [V("CAT", "Nurdiah 2016 rho 400-600 x Shah et al. 2016 cp 1700-1800", (400, 600), (1700, 1800))],
  [S("CAT", "light natural wood/bamboo 0.35-0.45", 0.35, 0.45)],
  ("porous", False, "Open weave plus culm porosity."),
  vnote=["Only the catalogue's sources."])

E("zellige_mosaic_tile", CERAMIC_BODY_VHC + [V("CAT", "Garcia et al. 2011 ceramic body rho 1900-2100 x cp 840",
                                               (1900, 2100), 840)],
  [S("CAT", "CRRC glazed clay tile 0.30-0.65 colour-dependent", 0.30, 0.65),
   S("CAT", "coloured glazes: cobalt ~0.25 (catalogue, glazed roof tile)", 0.25)],
  ("semi-porous", True, "Rule: the body, not the glaze. Fez clay body 6-10 % absorption (ISO 13006 BIIb): semi-porous "
                        "to porous."))

# the soil 'moist' item above uses (rho, cp) = (1, 2.4e6) only to express the catalogue's 2.4 MJ/(m3 K) directly
T["soil_earth"]["vhc"][-1] = VD("CAT", "ASHRAE HOF 2021 ch.26 'Soils': moist soil at 25 % gravimetric water ~2.4", 2.4)


# ── build ─────────────────────────────────────────────────────────────────────
def _floor(x, d):
    return math.floor(x * 10 ** d + 1e-9) / 10 ** d


def _ceil(x, d):
    return math.ceil(x * 10 ** d - 1e-9) / 10 ** d


def _range(items, d):
    used = [it for it in items if it["use"]]
    if not used:
        raise ValueError("no used evidence")
    return [_floor(min(it["lo"] for it in used), d), _ceil(max(it["hi"] for it in used), d)]


def catalogue():
    return json.loads(C.HIERARCHY.read_text())["materials"]


def cat_sr_values(m):
    sr = m.get("solar_reflectance") or {}
    return [sr[k] for k in ("value", "new", "aged") if sr.get(k) is not None]


def compile_entries():
    cat = catalogue()
    out, flags = {}, []
    for e in cat:
        t = T[e]
        vr, sr = _range(t["vhc"], 3), _range(t["sr"], 2)
        vsrc = [_fmt(it) for it in t["vhc"]] + list(t["vnote"])
        vsrc.append("range_basis: envelope (min-max) of the used values above, rounded outward to 0.001")
        v = cat[e]["vhc_value_MJm3K"]
        tol = 0.5 * 10 ** -len(repr(float(v)).split(".")[1])      # the catalogue value's own rounding
        if not vr[0] <= v <= vr[1] and min(abs(v - vr[0]), abs(v - vr[1])) <= tol + 1e-12:
            vr = [min(vr[0], v), max(vr[1], v)]
            vsrc.append(f"range_basis: bound extended to the catalogue's stored value {v:g}, which is a rounding of "
                        f"a value inside the envelope")
        ssrc = [_fmt(it) for it in t["sr"]] + list(t["snote"])
        ssrc.append("range_basis: envelope of the used values above (new to weathered, colour as the entry describes)")
        por, pb, pnote = t["por"]
        legacy = cat[e]["legacy_porosity_label"]
        if por != legacy and "CHANGED" not in pnote and "Coating entry" not in pnote:
            raise ValueError(f"{e}: porosity {legacy} -> {por} without a CHANGED note")
        out[e] = {"vhc_range": vr, "vhc_sources": vsrc, "vhc_borderline": len(C.bands_touched(*vr)) > 1,
                  "sr_range": sr, "sr_sources": ssrc, "porosity_final": por, "porosity_borderline": pb,
                  "porosity_note": f"{pnote} (catalogue legacy label: {legacy})"}
        v = cat[e]["vhc_value_MJm3K"]
        if not vr[0] <= v <= vr[1]:
            flags.append({"entry": e, "field": "vhc", "catalogue": v, "range": vr})
        for s in cat_sr_values(cat[e]):
            if not sr[0] <= s <= sr[1]:
                flags.append({"entry": e, "field": "sr", "catalogue": s, "range": sr})
        for line in t["vnote"]:
            if line.startswith("FLAG"):
                flags.append({"entry": e, "field": "vhc_note", "note": line})
    return out, flags


def validate(entries, flags):
    cat = catalogue()
    errs = []
    if set(entries) != set(cat) or len(entries) != 107:
        errs.append(f"entries {len(entries)} vs catalogue {len(cat)}; diff {set(cat) ^ set(entries)}")
    fields = set(C.RANGES_SCHEMA["entries"]["<entry id>"])
    for e, r in entries.items():
        if set(r) != fields:
            errs.append(f"{e}: fields {sorted(set(r) ^ fields)}")
        for f, top in (("vhc_range", None), ("sr_range", 1.0)):
            lo, hi = r[f]
            if not (0 < lo <= hi) or (top is not None and hi > top):
                errs.append(f"{e}: bad {f} {r[f]}")
        if not r["vhc_sources"] or not r["sr_sources"] or not r["porosity_note"]:
            errs.append(f"{e}: empty sources / note")
        if r["porosity_final"] not in ("non-porous", "semi-porous", "porous"):
            errs.append(f"{e}: porosity_final {r['porosity_final']}")
        if not isinstance(r["porosity_borderline"], bool) or not isinstance(r["vhc_borderline"], bool):
            errs.append(f"{e}: borderline flags must be bool")
        if r["vhc_borderline"] != (len(C.bands_touched(*r["vhc_range"])) > 1):
            errs.append(f"{e}: vhc_borderline disagrees with bands_touched")
    for e, t in T.items():
        for it in t["vhc"] + t["sr"]:
            if it["src"] not in BIB:
                errs.append(f"{e}: source key {it['src']} not in BIB")
    for f in flags:
        if f["field"] == "vhc" and not any(s.startswith("FLAG") and f"{f['catalogue']:g}" in s
                                           for s in entries[f["entry"]]["vhc_sources"]):
            errs.append(f"{f['entry']}: catalogue vhc {f['catalogue']} outside {f['range']} and not flagged")
        if f["field"] == "sr":
            errs.append(f"{f['entry']}: catalogue SR {f['catalogue']} outside {f['range']}")
    return errs


def build(write=True):
    entries, flags = compile_entries()
    errs = validate(entries, flags)
    if errs:
        raise SystemExit("validation failed:\n  " + "\n  ".join(errs))
    doc = {"version": VERSION, "created": CREATED, "catalogue_sha256": C.sha256_file(C.HIERARCHY),
           "cutoffs": {"vhc": list(C.VHC_CUTOFFS)}, "porosity_rule": C.POROSITY_RULE, "entries": entries,
           "bibliography": BIB,
           "catalogue_flags": [f for f in flags if f["field"] in ("vhc", "vhc_note")],
           "code": {"script": "scripts/final_ranges.py", "sha256": C.sha256_file(__file__)}}
    if write:
        C.DATA.mkdir(parents=True, exist_ok=True)
        C.RANGES.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
        SRC_DIR.mkdir(parents=True, exist_ok=True)
        (SRC_DIR / "bibliography.json").write_text(json.dumps(BIB, indent=1, ensure_ascii=False) + "\n")
        with open(SRC_DIR / "evidence.tsv", "w", newline="") as f:
            w = csv.writer(f, delimiter="\t")
            w.writerow(["entry", "quantity", "source", "row", "rho_kgm3", "cp_JkgK", "absorptance", "lo", "hi", "used",
                        "why_not_used"])
            for e in sorted(T):
                for q in ("vhc", "sr"):
                    for it in T[e][q]:
                        w.writerow([e, q, it["src"], it["row"],
                                    "" if it.get("rho") is None else "-".join(_num(x) for x in sorted(set(it["rho"]))),
                                    "" if it.get("cp") is None else "-".join(_num(x) for x in sorted(set(it["cp"]))),
                                    "" if not it.get("absorptance") else "-".join(_num(x) for x in
                                                                                 sorted(set(it["absorptance"]))),
                                    f"{it['lo']:.4f}", f"{it['hi']:.4f}", it["use"], it["why"] or ""])
        print(f"wrote {C.RANGES.relative_to(C.NEW)} ({len(entries)} entries), "
              f"{(SRC_DIR / 'evidence.tsv').relative_to(C.NEW)}, {(SRC_DIR / 'bibliography.json').relative_to(C.NEW)}")
    return doc


def check():
    doc = build(write=False)
    disk = json.loads(C.RANGES.read_text())
    same = {k: disk.get(k) == doc[k] for k in ("entries", "catalogue_sha256", "cutoffs", "porosity_rule")}
    if not all(same.values()):
        raise SystemExit(f"{C.RANGES} differs from this table: {same}")
    if disk["catalogue_sha256"] != C.sha256_file(C.HIERARCHY):
        raise SystemExit("catalogue changed since the table was built")
    print(f"ok: {C.RANGES.relative_to(C.NEW)} matches the table and the catalogue ({len(disk['entries'])} entries)")


# ── report ────────────────────────────────────────────────────────────────────
def _union(keys, ranges):
    return C.union_range(keys, "vhc_range", ranges)


def _thermal_status(keys, ranges):
    rng = _union(keys, ranges)
    bands = C.bands_touched(*rng)
    return rng, bands


def _porosity_status(keys, ranges):
    vals = {ranges[k]["porosity_final"] for k in keys}
    if len(vals) != 1:
        return "disagree", None
    return ("borderline" if any(ranges[k]["porosity_borderline"] for k in keys) else "clear"), vals.pop()


def stage1_rows():
    return [json.loads(l) for l in S1_ANSWERS.read_text().splitlines() if l.strip()]


def stage2_markers():
    """[(episode, number, entry, accepted entries under final_common.paint_rule, rule)]"""
    facts = json.loads(S2_FACTS.read_text())
    eps = {e["episode_id"]: e for e in json.loads(S2_EPISODES.read_text())}
    exp = {e["episode_id"]: e for e in json.loads(C.ANN_S2.read_text())["episodes"]}
    out = []
    for eid, f in facts.items():
        num2sid = {v["number"]: sid for sid, v in eps[eid]["markers"].items()}
        surfaces = exp[eid]["answers"]["surfaces"]
        for n, m in f["markers"].items():
            s = surfaces.get(num2sid[int(n)], {})
            ref = C.paint_rule(m.get("entry"), s.get("substrate_known"), s.get("substrate_hierarchy_id"),
                               s.get("object_name"))
            out.append((eid, int(n), m.get("entry"), ref["accepted"], ref["rule"]))
    return out


def report(ranges=None, extra=None):
    ranges = ranges or json.loads(C.RANGES.read_text())["entries"]
    cat = catalogue()
    lines = []
    p = lines.append
    tb = [e for e, r in ranges.items() if r["vhc_borderline"]]
    pb = [e for e, r in ranges.items() if r["porosity_borderline"]]
    p(f"entries: {len(ranges)}; thermal borderline {len(tb)}; porosity borderline {len(pb)}")
    band_change = [e for e in ranges if not ranges[e]["vhc_borderline"]
                   and C.bands_touched(*ranges[e]["vhc_range"])[0] != cat[e]["vhc_class"]]
    p(f"  clear-cut entries whose band differs from the catalogue vhc_class: {band_change}")
    p(f"  porosity_final differs from legacy label: "
      f"{[(e, cat[e]['legacy_porosity_label'], r['porosity_final']) for e, r in ranges.items() if r['porosity_final'] != cat[e]['legacy_porosity_label']]}")
    final_entries = set(C.FINAL_ENTRIES)
    p(f"  among the 104 final entries (paint removed): thermal borderline "
      f"{sum(ranges[e]['vhc_borderline'] for e in final_entries)}, porosity borderline "
      f"{sum(ranges[e]['porosity_borderline'] for e in final_entries)}")
    p("  thermal borderline entries: " + ", ".join(sorted(tb)))

    # Stage 1 points
    rows = stage1_rows()
    st = Counter()
    clear_band = Counter()
    groups = defaultdict(Counter)
    elig = Counter()
    por = Counter()
    mism = Counter()
    split_of = {}
    if C.SPLITS.exists():
        split_of = C.load_splits().get("buildings", {})
    by_split = Counter()
    for r in rows:
        ph = r.get("physics") or {}
        keys = ph.get("candidate_keys")
        if not keys:
            st["no_candidate_keys"] += 1
            continue
        rng, bands = _thermal_status(keys, ranges)
        status = "borderline" if len(bands) > 1 else "clear"
        st[status] += 1
        if status == "clear":
            clear_band[bands[0]] += 1
        by_split[(split_of.get(r.get("scene_id"), "unknown"), status)] += 1
        groups[tuple(keys)][status] += 1
        tm = ph.get("thermal_mass") or {}
        e_ok = bool(tm.get("eligible"))
        elig[(e_ok, status)] += 1
        if status == "clear" and tm.get("label") and tm["label"] != bands[0]:
            mism[(tm["label"], bands[0])] += 1
        ps, plab = _porosity_status(keys, ranges)
        por[ps] += 1
    n_keys = st["clear"] + st["borderline"]
    p(f"\nStage 1 points ({len(rows)}; {S1_ANSWERS.relative_to(C.NEW)}):")
    p(f"  with candidate keys {n_keys}: thermal clear-cut {st['clear']}, borderline {st['borderline']}; "
      f"no candidate keys (no physics key) {st['no_candidate_keys']}")
    p(f"  clear-cut points by band: {dict(clear_band)}")
    if split_of:
        p(f"  by split ({C.SPLITS.relative_to(C.NEW)}; split, status): {dict(sorted(by_split.items()))}")
    p(f"  thermal by frozen eligibility (eligible, status): {dict(elig)}")
    p(f"  clear-cut points whose band differs from the current consensus label (old, new): {dict(mism)}")
    p(f"  porosity over candidates: {dict(por)} (disagree = candidates' porosity_final differ -> unscored in "
      f"final_keys)")
    p("  thermal status by candidate-key group (points):")
    for keys, c in sorted(groups.items(), key=lambda kv: -sum(kv[1].values())):
        rng = _union(list(keys), ranges)
        name = keys[0] if len(keys) == 1 else f"{keys[0]} +{len(keys) - 1}"
        p(f"    {sum(c.values()):4d}  {name:36s} {rng} -> {'/'.join(C.bands_touched(*rng))}  {dict(c)}")

    # Stage 2 markers
    ms = stage2_markers()
    s_entry, s_rule = Counter(), Counter()
    p_rule = Counter()
    s_clear_band, s_by_entry = Counter(), defaultdict(Counter)
    for eid, n, entry, accepted, rule in ms:
        if entry is None:
            s_entry["no_entry"] += 1
        else:
            s_entry["borderline" if ranges[entry]["vhc_borderline"] else "clear"] += 1
        if not accepted:
            s_rule["unscored (no entry / paint off wall-ceiling)"] += 1
            continue
        bands = C.bands_touched(*_union(accepted, ranges))
        s_rule["borderline" if len(bands) > 1 else "clear"] += 1
        label = accepted[0] if len(accepted) == 1 else f"group:{rule}"
        s_by_entry[label]["borderline" if len(bands) > 1 else "clear"] += 1
        if len(bands) == 1:
            s_clear_band[bands[0]] += 1
        p_rule[_porosity_status(accepted, ranges)[0]] += 1
    p(f"\nStage 2 markers ({len(ms)}; {S2_FACTS.relative_to(C.NEW)}):")
    p(f"  by stored entry (paint entries use their own range): {dict(s_entry)}")
    p(f"  under final_common.paint_rule (accepted entries' union): {dict(s_rule)}")
    p(f"  paint rule applied: {dict(Counter(r for *_, r in ms if r))}")
    p(f"  clear-cut markers by band (paint rule): {dict(s_clear_band)}")
    p(f"  porosity under the paint rule: {dict(p_rule)}")
    p("  thermal status by reference (paint rule):")
    for k, c in sorted(s_by_entry.items(), key=lambda kv: -sum(kv[1].values())):
        p(f"    {sum(c.values()):4d}  {k:44s} {dict(c)}")

    # sensitivity
    p("\nSensitivity (Stage 1 points):")
    hw = ('hardwood_oak', 'hardwood_maple', 'tropical_hardwood_ipe', 'tropical_hardwood_merbau', 'tropical_hardwood_teak')
    n_hw = sum(c for k, cc in groups.items() if k == hw for c in cc.values())
    no_ipe = _union([k for k in hw if k != "tropical_hardwood_ipe"], ranges)
    p(f"  hardwood group ({n_hw} points) without ipe: {no_ipe} -> {C.bands_touched(*no_ipe)}")
    pl = ('plaster_cement', 'plaster_lime', 'gypsum_plaster_juss', 'lime_surkhi_plaster', 'mud_plaster_earthen', 'tadelakt')
    n_pl = sum(c for k, cc in groups.items() if k == pl for c in cc.values())
    p(f"  plaster group ({n_pl} points) is {_union(list(pl), ranges)}; with the unverified Binici 2014 value "
      f"(0.714) it would be borderline")
    text = "\n".join(lines)
    print(text)
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["build", "check", "report"])
    a = ap.parse_args()
    if a.cmd == "build":
        build()
        report()
    elif a.cmd == "check":
        check()
    else:
        report()


if __name__ == "__main__":
    main()
