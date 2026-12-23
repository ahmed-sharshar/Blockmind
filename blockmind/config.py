"""
blockmind.config — single source of truth for paths, constants and credentials.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

# ── ROOTS ──────────────────────────────────────────────────────────────────────

PKG_ROOT   = Path(__file__).resolve().parent
REPO_ROOT  = PKG_ROOT.parent
DATA_DIR   = REPO_ROOT / "data"
RESULTS_DIR = REPO_ROOT / "results"
SCRIPTS_DIR = REPO_ROOT / "scripts"

# Matterport3D scans live outside this repo (218 GB); only needed to run new
# inference, never to re-score existing results. 90 scans are present.
SCANS_ROOT = Path(os.environ.get(
    "BLOCKMIND_SCANS_ROOT",
    str(REPO_ROOT / "dataset/v1/scans"),
))

# ── GROUND-TRUTH DATA FILES ────────────────────────────────────────────────────

HIERARCHY_V26 = DATA_DIR / "material_hierarchy_v2_6.json"
HIERARCHY_V27 = DATA_DIR / "material_hierarchy.json"
LOOKUP_TABLE  = DATA_DIR / "mpcat40_lookup_table.json"
# Classes left unscored for v2.7 (every candidate carries the same band).
UNSCORED_CLASSES = DATA_DIR / "unscored_classes_v2_7.json"

# ── mpcat40 ────────────────────────────────────────────────────────────────────

# void, plant, tv_monitor, lighting, gym_equipment, misc, unlabeled
EXCLUDED_MPCAT40 = {0, 14, 22, 28, 33, 40, 41}

# ── CREDENTIALS ────────────────────────────────────────────────────────────────

_SECRETS_FILE = REPO_ROOT / ".secrets.json"


def anthropic_api_key() -> str:
    """Resolve the Anthropic key: env var first, then local .secrets.json.

    Set ANTHROPIC_API_KEY or write {"anthropic_api_key": "..."} into
    <repo>/.secrets.json (which must never be committed).
    """
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if key:
        return key
    if _SECRETS_FILE.exists():
        try:
            with open(_SECRETS_FILE) as f:
                key = str(json.load(f).get("anthropic_api_key", "")).strip()
        except Exception as exc:                       # pragma: no cover
            raise RuntimeError(f"could not read {_SECRETS_FILE}: {exc}") from exc
        if key:
            return key
    raise RuntimeError(
        "No Anthropic API key. Set ANTHROPIC_API_KEY in the environment, or "
        f"create {_SECRETS_FILE} containing "
        '{"anthropic_api_key": "sk-ant-..."}'
    )


# ── MODELS ─────────────────────────────────────────────────────────────────────

SUBJECT_MODEL = "claude-sonnet-4-6"      # default model of the Stage 2 runner (the scripts pass --model)

