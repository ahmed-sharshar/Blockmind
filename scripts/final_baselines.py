#!/usr/bin/env python3
"""BLOCKMIND final protocol (2026-12-09): the baselines, written as prediction rows (model "baseline:<name>") so that
scripts/final_score.py scores them exactly like a model (same cells, same metrics, same intervals).

Review "Baselines" (docs/BENCHMARK.md; analysis plan docs/BENCHMARK.md):
  majority            every field of every experiment: the most common key value among the scored test cells
                      (Stage 1, Stage 2, question sets). Stage 2 also: always_hit, always_not_hit, side_rule (outdoor
                      marker = hit, indoor = not_hit; S2-A, M_applyA, Q-GD).
  frequency guessing  computed inside the scorer (final_score.chance_frequency: 1,000 draws in the key's proportions,
                      seed 20261209, mean) beside every field; not written as rows (1,000 draws per item).
  CLIP / SigLIP       zero-shot S1-A from a 224 x 224 crop centred on the point in the UNMARKED photo (Stage 1
                      points: data/annotation_tasks/stage1/<asset> at the annotated pixel; Level 2 points: the walk frame
                      source_image at source_position): material = argmax over the 15 options of "a close-up photo of
                      a {material} surface"; reflectance = "a glossy, shiny surface with highlights" vs "a matte,
                      non-reflective surface". Checkpoints recorded in run.json:
                        siglip    google/siglip-so400m-patch14-384 (transformers; the crop is resized by its processor)
                        openclip  OpenCLIP ViT-L-14 / laion2b_s32b_b82k (open_clip)
  catalogue lookup    S1-P from a material label: the thermal band and porosity most often accepted for that final
                        material among the scored test points (one table, label -> band):
                        lookup_gold_material      from the point's gold material (what knowing the material gives)
                        lookup_own:<config>       from that configuration's own S1-A answer (cannot_tell -> cannot_tell)
                      and, kept exactly as before (scripts/l1_v5_open.py floors), object_prior_lookup: the most common
                      gold band (porosity) per object name on the same points.
  heat_capacity_estimate (2026-12-10): every baseline row carries a number, as the models must (the S1-P prompt
                      requires one; "null" was scored as an abstention). A lookup gives the geometric mean of the
                      catalogue values of its label (gold material, own S1-A answer) or object name over the scored
                      test points; a label or object without catalogue values gives the representative value of its
                      looked-up band; the majority gives the representative value of the majority band. Band
                      representative = the median of the per-point catalogue values (geometric mean of a point's
                      candidates) among the test points whose value lies in that band, so its band is that band. Where
                      a lookup has no band either (no table entry; own S1-A answer cannot_tell), the number is the
                      median over all test points (the bands stay cannot_tell). Frequency guessing is scored on the
                      bands only (final_score.chance_frequency); it has no number.

  $PY  scripts/final_baselines.py deterministic [--data data/benchmark]   # majority, side rule, lookups
  $PY  scripts/final_baselines.py lookup-own --runs results/stage1
  $PYS scripts/final_baselines.py clip --model siglip --gpu 7                   # GPU 7 only
Outputs: results/baselines/<name>/<stage>/predictions.jsonl + run.json (--out writes elsewhere). Until the
final Stage 1 key exists the deterministic and CLIP baselines use the v6 points (recorded in run.json "key_source").
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys

NEW = Path(__file__).resolve().parents[1]
ROOT = NEW
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_common as C  # noqa: E402
import final_score as FS  # noqa: E402

OUT = C.RESULTS / "baselines"
NS, CT = C.NS, C.CT
CHECKPOINTS = {"siglip": ("transformers", "google/siglip-so400m-patch14-384"),
               "openclip": ("open_clip", "ViT-L-14", "laion2b_s32b_b82k")}
MATERIAL_PROMPT = "a close-up photo of a {material} surface"
REFLECTANCE_PROMPTS = {"reflective": "a glossy, shiny surface with highlights", "non_reflective": "a matte, non-reflective surface"}
CROP = 224


def rid(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def row(name, stage, experiment, family, item_id, condition, answer, note):
    return C.prediction_row(stage=stage, experiment=experiment, family=family, item_id=item_id, condition=condition,
                            variant="main", sample=0, answer=answer, valid=all(v is not None for v in answer.values()),
                            stop_reason="baseline", model=f"baseline:{name}", model_version=note,
                            request_id=rid(name, experiment, item_id, condition), usage=None)


def write(name, stage, rows_, record):
    out = Path(OUT) / name / stage
    out.mkdir(parents=True, exist_ok=True)
    (out / "predictions.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows_))
    rec = {"protocol": C.PROTOCOL, "experiment_set": stage, "model": f"baseline:{name}", "model_version": record.get("note"),
           "provider": "local", "date_started": datetime.now(timezone.utc).isoformat(), "temperature": None,
           "sampling": "deterministic", "thinking": False, "reasoning_cap": 0, "effort": None, "answer_budgets": None,
           "image_resolution": record.get("image_resolution"), "dataset_sha256": record.get("dataset_sha256"),
           "prompt_sha256": record.get("prompt_sha256"), "code_sha256": C.sha256_file(__file__), **record}
    (out / "run.json").write_text(json.dumps(rec, indent=1) + "\n")
    print(f"{out}: {len(rows_)} rows")


def test_keys(data):
    """Keys restricted to the test split (dev buildings are never used, not even for a majority)."""
    return FS.Keys(data, "test", allow_fallback=True)


def key_record(keys):
    return {"key_source": keys.notes or ["final keys"], "split": "test (majorities and lookup tables from the test key)"}


# ── Stage 1 ───────────────────────────────────────────────────────────────────
def point_value(a):
    """A Stage 1 point's catalogue heat capacity: the geometric mean of its candidates' catalogue values (None without)."""
    v = [x for x in ((a["physics"].get("heat_capacity_estimate") or {}).get("catalogue_values") or [])
         if isinstance(x, (int, float)) and x > 0]
    return float(math.exp(sum(map(math.log, v)) / len(v))) if v else None


def number_tables(keys):
    """(band -> representative value, overall median, object name -> geometric mean) over the scored test points. The
    representative value of a band = the median of the point values lying in that band (so its band is that band)."""
    pts = [a for a in keys.s1.values() if keys.keep_building(a["scene_id"])]
    vals = [(a, point_value(a)) for a in pts]
    vals = [(a, v) for a, v in vals if v is not None]
    med = lambda xs: (sorted(xs)[len(xs) // 2] if len(xs) % 2 else 0.5 * sum(sorted(xs)[len(xs) // 2 - 1:len(xs) // 2 + 1])) if xs else None
    rep = {b: med([v for _, v in vals if C.vhc_band(v) == b]) for b in ("low", "medium", "high")}
    rep = {b: v for b, v in rep.items() if v is not None}
    by_obj = defaultdict(list)
    for a, v in vals:
        by_obj[a.get("object_name")].append(v)
    obj = {o: float(math.exp(sum(map(math.log, xs)) / len(xs))) for o, xs in by_obj.items()}
    return rep, med([v for _, v in vals]), obj


def number_for(label_value, band, rep, overall):
    """The heat-capacity number of a lookup row: the label's own value, else its band's representative, else the
    overall median."""
    if isinstance(label_value, (int, float)):
        return float(label_value)
    if band in rep:
        return rep[band]
    return overall


def s1_tables(keys):
    """Label -> most often accepted thermal band / porosity among the scored test points; per-label catalogue values."""
    tm, po, vals = defaultdict(Counter), defaultdict(Counter), defaultdict(list)
    for a in keys.s1.values():
        if not keys.keep_building(a["scene_id"]) or not a.get("eligible_material") or not a.get("material_label"):
            continue
        lab = a["material_label"]
        t, p = a["physics"]["thermal_mass"], a["physics"]["porosity"]
        if t.get("eligible") and t.get("accepted"):
            for b in t["accepted"]:
                tm[lab][b] += 1.0 / len(t["accepted"])
        if p.get("eligible") and p.get("label"):
            po[lab][p["label"]] += 1
        h = a["physics"].get("heat_capacity_estimate") or {}
        vals[lab] += [v for v in h.get("catalogue_values") or [] if isinstance(v, (int, float)) and v > 0]
    top = lambda c: c.most_common(1)[0][0] if c else None
    return ({l: top(c) for l, c in tm.items()}, {l: top(c) for l, c in po.items()},
            {l: float(math.exp(sum(map(math.log, v)) / len(v))) for l, v in vals.items() if v})


def s1_deterministic(keys):
    pts = [a for a in keys.s1.values() if keys.keep_building(a["scene_id"])]
    mat = Counter(a["material_label"] for a in pts if a.get("eligible_material") and a.get("material_label"))
    ref = Counter(a["reflectance"] for a in pts if a.get("eligible_reflectance"))
    tmc = Counter(b for a in pts if a["physics"]["thermal_mass"].get("clear_cut") for b in a["physics"]["thermal_mass"]["accepted"])
    poc = Counter(a["physics"]["porosity"]["label"] for a in pts if a["physics"]["porosity"].get("eligible"))
    rep, overall, obj_h = number_tables(keys)
    maj = {"material": mat.most_common(1)[0][0], "reflectance": ref.most_common(1)[0][0],
           "thermal_mass": tmc.most_common(1)[0][0], "porosity": poc.most_common(1)[0][0]}
    maj["heat_capacity_estimate"] = number_for(None, maj["thermal_mass"], rep, overall)
    tm_tab, po_tab, hce_tab = s1_tables(keys)
    obj_t, obj_p = defaultdict(Counter), defaultdict(Counter)
    for a in pts:      # every eligible point; a borderline point splits its weight over its accepted bands
        t, p = a["physics"]["thermal_mass"], a["physics"]["porosity"]
        if t.get("eligible") and t.get("accepted"):
            for band in t["accepted"]:
                obj_t[a["object_name"]][band] += 1.0 / len(t["accepted"])
        if p.get("eligible"):
            obj_p[a["object_name"]][p["label"]] += 1
    out = defaultdict(list)
    for a in keys.s1.values():         # rows for every point (dev included: the scorer drops dev)
        sid = a["sample_id"]
        # one-photo experiments only: the two-photo subsets are defined by the runs (points with a second view)
        for cond, exp in (("A", "S1-A"),):
            out["majority"].append(row("majority", "s1", exp, "A", sid, cond, {"material": maj["material"], "reflectance": maj["reflectance"]},
                                       "most common test-key value per field"))
        for cond, exp in (("P", "S1-P"),):
            out["majority"].append(row("majority", "s1", exp, "P", sid, cond,
                                       {"heat_capacity_estimate": maj["heat_capacity_estimate"], "thermal_mass": maj["thermal_mass"],
                                        "porosity": maj["porosity"]}, "most common test-key value per field"))
            lab = a.get("material_label")
            out["lookup_gold_material"].append(row(
                "lookup_gold_material", "s1", exp, "P", sid, cond,
                {"heat_capacity_estimate": number_for(hce_tab.get(lab), tm_tab.get(lab), rep, overall),
                 "thermal_mass": tm_tab.get(lab, CT), "porosity": po_tab.get(lab, CT)},
                "catalogue lookup from the gold material (label -> band table)"))
            o = a.get("object_name")
            ot = obj_t[o].most_common(1)[0][0] if obj_t[o] else CT
            out["object_prior_lookup"].append(row(
                "object_prior_lookup", "s1", exp, "P", sid, cond,
                {"heat_capacity_estimate": number_for(obj_h.get(o), ot, rep, overall), "thermal_mass": ot,
                 "porosity": obj_p[o].most_common(1)[0][0] if obj_p[o] else CT},
                "object name -> most common gold band (scripts/l1_v5_open.py floor, kept as before)"))
    rec = {**key_record(keys), "majority_values": maj, "lookup_tables": {"thermal": tm_tab, "porosity": po_tab,
                                                                          "heat_capacity_geomean": hce_tab},
           "heat_capacity_numbers": {"band_representative": rep, "overall_median": overall, "object_geomean": obj_h,
                                     "rule": "label / object value, else its band's representative, else the overall median"}}
    for name, rs in out.items():
        write(name, "stage1", rs, {**rec, "note": rs[0]["model_version"]})


def lookup_own(keys, run_roots):
    """S1-P rows from each configuration's own S1-A material answer (same label -> band table as the gold lookup)."""
    tm_tab, po_tab, hce_tab = s1_tables(keys)
    rep, overall, _ = number_tables(keys)
    for run in FS.discover(run_roots):
        if run.label.startswith("baseline:"):
            continue
        rows_ = []
        for r in run.rows:
            if r.get("experiment") not in ("S1-A", "S1-A2") or r.get("variant", "main") != "main":
                continue
            lab = (r.get("answer") or {}).get("material")
            exp, cond = ("S1-P", "P") if r["experiment"] == "S1-A" else ("S1-P2", "P2")
            if lab is None:          # the configuration's own answer was invalid: so is the lookup
                ans = {"heat_capacity_estimate": None, "thermal_mass": None, "porosity": None}
            elif lab == CT:          # no material: bands cannot_tell, the number the overall median (a number is required)
                ans = {"heat_capacity_estimate": overall, "thermal_mass": CT, "porosity": CT}
            else:
                ans = {"heat_capacity_estimate": number_for(hce_tab.get(lab), tm_tab.get(lab), rep, overall),
                       "thermal_mass": tm_tab.get(lab, CT), "porosity": po_tab.get(lab, CT)}
            rows_.append(row(f"lookup_own:{run.label}", "s1", exp, "P", r["item_id"], cond, ans,
                             f"catalogue lookup from {run.label}'s own S1-A answer"))
        if rows_:
            write(f"lookup_own_{run.label}", "stage1", rows_, {**key_record(keys), "source_run": str(run.path),
                                                               "note": f"lookup from {run.label} S1-A"})


# ── Stage 2 and question sets ─────────────────────────────────────────────────
def s2_deterministic(keys):
    key = keys.s2
    test = {iid: a for iid, a in key.items() if keys.keep_building(keys.building(a["episode_id"]))}
    fam_fields = defaultdict(lambda: defaultdict(Counter))
    for a in test.values():
        fam = a["family"]
        for f, g in a["gold"].items():
            e = a["eligible"].get(f)
            if isinstance(e, dict):
                for ch, ok in e.items():
                    if ok:
                        fam_fields[fam]["cell"][(g or {}).get(ch)] += 1
            elif e:
                acc = (a.get("accepted") or {}).get(f, g)
                for v in (acc if isinstance(acc, list) and f in ("reference_entry", "state") else [acc]):
                    fam_fields[fam][f][json.dumps(v)] += 1
    maj = {fam: {f: (c.most_common(1)[0][0] if f == "cell" else json.loads(c.most_common(1)[0][0])) for f, c in fs.items()}
           for fam, fs in fam_fields.items()}
    side = {(eid, n): m["side"] for (eid, n), m in keys.marker.items()}
    out = defaultdict(list)
    cond_of = {"P_surface": "vision", "P_opening": "vision", "D_same_type": "vision", "V_reseen": "vision",
               "A_exposure": "thinking", "B_passage": "thinking", "C_heating": "thinking"}
    for iid, a in key.items():
        fam, eid = a["family"], a["episode_id"]
        if fam not in cond_of:
            continue
        exp, cond = FS.EXPERIMENT_OF_FAMILY[fam], cond_of[fam]
        m = maj.get(fam, {})
        if fam == "A_exposure":
            for name, val in (("majority", lambda k: m.get("cell")), ("always_hit", lambda k: "hit"),
                              ("always_not_hit", lambda k: "not_hit"),
                              ("side_rule", lambda k: "hit" if side.get((eid, int(k.split("_")[1]))) == "exterior" else "not_hit")):
                ans = {k: {"sun": val(k), "rain": val(k)} for k in a["gold"]}
                out[name].append(row(name, "s2", exp, fam, iid, cond, ans, name))
            continue
        if fam == "P_surface":
            ans = {f: m.get(f) for f in ("reference_entry", "reflectance", "finish", "shelter")}
        elif fam == "P_opening":
            ans = {f: m.get(f) for f in ("kind", "width", "see_through", "blocking", "state")}
        elif fam == "B_passage":
            ans = {"passes": m.get("passes")}
        elif fam == "V_reseen":
            ans = {"images": m.get("images")}
        else:
            ans = {"answer": m.get("answer")}
        out["majority"].append(row("majority", "s2", exp, fam, iid, cond, ans, "most common test-key value per field"))
    rec = {**key_record(keys), "majority_values": maj}
    for name, rs in out.items():
        write(name, "stage2", rs, {**rec, "note": name})


def q_deterministic(keys):
    if not keys.q:
        print("no final question key yet: question-set baselines skipped")
        return
    by = defaultdict(lambda: defaultdict(Counter))
    for k in keys.q.values():
        if keys.keep_building(keys.building(k["episode_id"])):
            for f, g in k["gold"].items():
                by[k["family"]][f][g] += 1
    maj = {fam: {f: c.most_common(1)[0][0] for f, c in fs.items()} for fam, fs in by.items()}
    rows_ = []
    side_rows = []
    for iid, k in keys.q.items():
        fam = k["family"]
        it = keys.q_items.get(iid, {})
        fields = it.get("fields") or list(k["gold"])
        exp = C.Q_FAMILIES[fam][0]
        rows_.append(row("majority", "q", exp, fam, iid, "photos", {f: maj.get(fam, {}).get(f) for f in fields},
                         "most common test-key value per field"))
        if fam == "glass_door":
            n = (it.get("markers") or [None])[0]
            v = "hit" if keys.marker.get((k["episode_id"], n), {}).get("side") == "exterior" else "not_hit"
            side_rows.append(row("side_rule", "q", exp, fam, iid, "photos", {f: v for f in fields}, "side_rule"))
    write("majority", "questions", rows_, {**key_record(keys), "majority_values": maj, "note": "majority"})
    if side_rows:
        write("side_rule", "questions", side_rows, {**key_record(keys), "note": "side_rule"})


# ── CLIP / SigLIP ─────────────────────────────────────────────────────────────
def unmarked_source(a):
    """(path, x_norm, y_norm) of the unmarked photo of a Stage 1 point."""
    if a["sample_id"].startswith("hp_"):
        o = a.get("original_point") or {}
        pos = o.get("position") or {}
        return str(C.SITE_L1 / pos["asset"]), pos.get("x_normalized"), pos.get("y_normalized")
    pos = a.get("source_position") or {}
    return str(C.local(a["source_image"])), pos.get("x_normalized"), pos.get("y_normalized")


def crop(path, xn, yn, size=CROP):
    """A size x size square centred on the point (shifted inside the image at the borders)."""
    from PIL import Image
    with Image.open(path) as im:
        img = im.convert("RGB")
    w, h = img.size
    cx, cy = xn * (w - 1), yn * (h - 1)
    x0 = int(round(min(max(cx - size / 2, 0), w - size)))
    y0 = int(round(min(max(cy - size / 2, 0), h - size)))
    return img.crop((x0, y0, x0 + size, y0 + size))


def check_gpu(gpu):
    if str(gpu) != "7":
        raise SystemExit("this agent may use GPU 7 only")
    q = subprocess.run(["nvidia-smi", "--query-gpu=index,memory.used", "--format=csv,noheader,nounits"],
                       capture_output=True, text=True).stdout
    used = {l.split(",")[0].strip(): int(l.split(",")[1]) for l in q.strip().splitlines()}
    if used.get("7", 0) > 2000:
        raise SystemExit(f"GPU 7 is busy ({used.get('7')} MiB used); wait")


def clip_baseline(keys, which, gpu, batch=32):
    check_gpu(gpu)
    os.environ["CUDA_VISIBLE_DEVICES"] = str(gpu)
    import torch
    src = {r["sample_id"]: r for r in FS.rows(C.S1_RING / "answers.jsonl")}     # v6 rows carry the image positions
    ids = sorted(keys.s1)
    texts = [MATERIAL_PROMPT.format(material=m) for m in C.S1_MATERIALS] + list(REFLECTANCE_PROMPTS.values())
    dev = "cuda"
    if which == "siglip":
        from transformers import AutoModel, AutoProcessor
        name = CHECKPOINTS["siglip"][1]
        model = AutoModel.from_pretrained(name, torch_dtype=torch.float16).to(dev).eval()
        proc = AutoProcessor.from_pretrained(name)
        with torch.no_grad():
            ti = proc(text=texts, padding="max_length", return_tensors="pt").to(dev)
            tfeat = model.get_text_features(**ti).float()
        resolution = f"{CROP}x{CROP} crop -> processor {proc.image_processor.size}"
        revision = getattr(model.config, "_commit_hash", None)

        def encode(imgs):
            with torch.no_grad():
                pi = proc(images=imgs, return_tensors="pt").to(dev)
                return model.get_image_features(pixel_values=pi["pixel_values"].half()).float()
    else:
        import open_clip
        arch, pretrained = CHECKPOINTS["openclip"][1:]
        model, _, preprocess = open_clip.create_model_and_transforms(arch, pretrained=pretrained, device=dev)
        model.eval()
        tok = open_clip.get_tokenizer(arch)
        with torch.no_grad():
            tfeat = model.encode_text(tok(texts).to(dev)).float()
        resolution = f"{CROP}x{CROP} crop -> open_clip preprocess (224)"
        revision = f"open_clip {open_clip.__version__} {arch} {pretrained}"

        def encode(imgs):
            with torch.no_grad():
                return model.encode_image(torch.stack([preprocess(i) for i in imgs]).to(dev)).float()
    tfeat = tfeat / tfeat.norm(dim=-1, keepdim=True)
    nm = len(C.S1_MATERIALS)
    rows_, scores = [], {}
    for i in range(0, len(ids), batch):
        chunk = ids[i:i + batch]
        imgs = [crop(*unmarked_source(src[s])) for s in chunk]
        f = encode(imgs)
        f = f / f.norm(dim=-1, keepdim=True)
        sim = (f @ tfeat.T).cpu().numpy()
        for s, v in zip(chunk, sim):
            mat = C.S1_MATERIALS[int(v[:nm].argmax())]
            refl = list(REFLECTANCE_PROMPTS)[int(v[nm:].argmax())]
            scores[s] = {"material": [round(float(x), 5) for x in v[:nm]], "reflectance": [round(float(x), 5) for x in v[nm:]]}
            for cond, exp in (("A", "S1-A"),):
                rows_.append(row(which, "s1", exp, "A", s, cond, {"material": mat, "reflectance": refl},
                                 " ".join(map(str, CHECKPOINTS[which]))))
        print(f"{which}: {min(i + batch, len(ids))}/{len(ids)}", flush=True)
    rec = {**key_record(keys), "checkpoint": list(CHECKPOINTS[which]), "revision": revision, "image_resolution": resolution,
           "prompts": {"material": MATERIAL_PROMPT, "options": list(C.S1_MATERIALS), "reflectance": REFLECTANCE_PROMPTS},
           "crop": f"{CROP} px square centred on the point in the unmarked photo (shifted inside at the borders)",
           "gpu": str(gpu), "torch": torch.__version__, "note": " ".join(map(str, CHECKPOINTS[which]))}
    write(which, "stage1", rows_, rec)
    (Path(OUT) / which / "stage1" / "similarities.json").write_text(json.dumps(scores) + "\n")


def main(argv=None):
    global OUT
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("deterministic")
    d.add_argument("--data", default=str(C.DATA))
    lo = sub.add_parser("lookup-own")
    lo.add_argument("--data", default=str(C.DATA))
    lo.add_argument("--runs", nargs="+", default=[str(C.RESULTS / "stage1")])
    c = sub.add_parser("clip")
    c.add_argument("--data", default=str(C.DATA))
    c.add_argument("--model", choices=sorted(CHECKPOINTS), required=True)
    c.add_argument("--gpu", default="7")
    for p_ in (d, lo, c):
        p_.add_argument("--out", default=str(OUT), help="output root (default results/baselines)")
    a = ap.parse_args(argv)
    OUT = Path(a.out)
    keys = test_keys(a.data)
    if a.cmd == "deterministic":
        s1_deterministic(keys)
        s2_deterministic(keys)
        q_deterministic(keys)
    elif a.cmd == "lookup-own":
        lookup_own(keys, a.runs)
    else:
        clip_baseline(keys, a.model, a.gpu)


if __name__ == "__main__":
    main()
