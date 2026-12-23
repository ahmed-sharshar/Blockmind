#!/usr/bin/env python3
"""Recreate the MiniCPM-V-4.7-35B-A3B-FP8 folder the benchmark served (models/overlays/MiniCPM-V-4.7-35B-A3B-FP8).

The official FP8 repository's tokenizer_config.json points its auto_map at processing_minicpmv4_7.py, a file that is in
neither the FP8 nor the BF16 repository, so vLLM 0.32 / transformers 5.19 cannot load it as published. The runs used
the FP8 weights and configs unchanged, with three files replaced: tokenizer_config.json and tokenizer.json from the BF16
repository at a pinned revision, and an empty processor_config.json ({}; transformers 5.19 has the processor natively).
Every other file is a link into the Hugging Face cache. Needs huggingface_hub (any serving environment).

  python scripts/make_minicpm_overlay.py [--out models/overlays/MiniCPM-V-4.7-35B-A3B-FP8]
"""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from huggingface_hub import hf_hub_download, snapshot_download

FP8, FP8_REV = "openbmb/MiniCPM-V-4.7-35B-A3B-FP8", "747e8cf6c0203f78575b759ec4ed9d634780b6d1"
BF16, BF16_REV = "openbmb/MiniCPM-V-4.7-35B-A3B", "ee2d0a272c9d55db52a8b6841b6b24c9d0dda0a3"
EXPECTED = {"tokenizer_config.json": "9c3033c8e5b0274b09cde7b73df789b5e405f7b285ed2f4eb6b3a64af65c584e",
            "processor_config.json": "44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a",
            "tokenizer.json": "e4608c5d7b3f4f30ba83be16a82cdac856b2e7191d40f0a08cbacc76c2a926ee"}
OVERLAY = {"fp8_snapshot": FP8_REV, "tokenizer_processor_from": f"{BF16}@{BF16_REV}",
           "replaced": ["tokenizer_config.json", "processor_config.json", "tokenizer.json"],
           "reason": "FP8 repo tokenizer_config auto_map points to processing_minicpmv4_7.py, which is in neither repo; "
                     "transformers 5.19 has the processor natively"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="models/overlays/MiniCPM-V-4.7-35B-A3B-FP8")
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    snap = Path(snapshot_download(FP8, revision=FP8_REV))
    for f in snap.iterdir():
        if f.name not in EXPECTED and not (out / f.name).exists():
            (out / f.name).symlink_to(f.resolve())
    for name in ("tokenizer_config.json", "tokenizer.json"):
        shutil.copyfile(hf_hub_download(BF16, name, revision=BF16_REV), out / name)
    (out / "processor_config.json").write_text("{}")
    for name, digest in EXPECTED.items():
        got = hashlib.sha256((out / name).read_bytes()).hexdigest()
        if got != digest:
            raise SystemExit(f"{out / name}: sha256 {got}, expected {digest}")
    (out / "OVERLAY.json").write_text(json.dumps(OVERLAY))
    print(f"{out}: ready (FP8 {FP8_REV[:8]}, tokenizer from BF16 {BF16_REV[:8]})")


if __name__ == "__main__":
    main()
