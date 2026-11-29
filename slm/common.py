"""Shared constants and helpers for the SLM build runs."""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILDS = os.environ.get("SLM_BUILDS_DIR") or os.path.join(ROOT, "builds")   # override only for infrastructure tests
SEEDS = (1, 2, 3)
SIZES = ("2b", "4b", "9b", "27b")
# Round 1 ids are qwen3.5-<size>-s<seed>; round 2 ids (twelve questions) are qwen3.5-<size>-r2-s<seed>.
BUILDER_RE = re.compile(r"^qwen3\.5-(2b|4b|9b|27b)(-r2)?-s([123])$")

with open(os.path.join(HERE, "models.json"), encoding="utf-8") as _f:
    MODELS = json.load(_f)


def parse_builder(builder):
    """'qwen3.5-9b-s2' or 'qwen3.5-9b-r2-s2' -> ('9b', 2). Raises ValueError for anything else."""
    m = BUILDER_RE.match(builder)
    if not m:
        raise ValueError(f"not a model builder id: {builder!r} (expected qwen3.5-<2b|4b|9b|27b>[-r2]-s<1|2|3>)")
    return m.group(1), int(m.group(3))


def builder_round(builder):
    """1 for a round 1 id (six questions), 2 for a round 2 id (twelve questions)."""
    m = BUILDER_RE.match(builder)
    if not m:
        raise ValueError(f"not a model builder id: {builder!r}")
    return 2 if m.group(2) else 1


def all_model_builders():
    return [f"qwen3.5-{size}-s{seed}" for size in SIZES for seed in SEEDS]


def all_model_builders_r2():
    return [f"qwen3.5-{size}-r2-s{seed}" for size in SIZES for seed in SEEDS]


def hf_home():
    return os.environ.get("HF_HOME", os.path.join("/scratch", os.environ.get("USER", ""), "hf_cache"))


def snapshot_dir(size):
    """Local path of the pinned snapshot of a model in the Hugging Face cache."""
    m = MODELS[size]
    return os.path.join(hf_home(), "hub", "models--" + m["repo"].replace("/", "--"), "snapshots", m["revision"])
