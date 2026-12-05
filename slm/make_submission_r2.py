"""
Copy the round 2 ontologies into submission/owl/ (Step 8 of prompts/sol_round2_vs_human.md).

    python slm/make_submission_r2.py

For the human build of round 2 (branch human-build-v2, read from its worktree) and for every round 2
Qwen build that has an extension.ttl, it writes the Turtle file byte for byte as <name>.ttl and, if
the Turtle parses, the same triples in RDF/XML as <name>.owl. Every .owl file is read back and
compared with its .ttl file. It never overwrites or removes a file that is already there.
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from common import SEEDS, SIZES  # noqa: E402

OWL = os.path.join(ROOT, "submission", "owl")
HUMAN = os.environ.get("HUMAN_BUILD", "/scratch/sghos104/human-build-v2/builds/human")


def put(src, dst):
    if os.path.exists(dst):
        with open(src, "rb") as a, open(dst, "rb") as b:
            return "already there, identical" if a.read() == b.read() else "ALREADY THERE AND DIFFERENT (left as it is)"
    shutil.copyfile(src, dst)
    return "copied"


def convert(ttl, owl):
    import rdflib
    from rdflib.compare import isomorphic
    g = rdflib.Graph()
    try:
        g.parse(ttl, format="turtle")
    except Exception as e:
        return None, f"does not parse ({type(e).__name__}); no .owl"
    if not os.path.exists(owl):
        g.serialize(destination=owl, format="xml")
    back = rdflib.Graph()
    back.parse(owl, format="xml")
    from rdflib import OWL as O, RDF
    counts = {k: len(set(g.subjects(RDF.type, t))) for k, t in (("classes", O.Class), ("object properties", O.ObjectProperty),
                                                                 ("datatype properties", O.DatatypeProperty), ("individuals", O.NamedIndividual))}
    return counts, f"{len(g)} triples; .owl read back: {'same triples' if isomorphic(g, back) else 'DIFFERENT TRIPLES'}"


def main():
    import rdflib
    rows = []
    os.makedirs(os.path.join(OWL, "human"), exist_ok=True)
    os.makedirs(os.path.join(OWL, "llm"), exist_ok=True)
    commit = subprocess.run(["git", "-C", HUMAN, "log", "-1", "--format=%h"], stdout=subprocess.PIPE, text=True).stdout.strip()
    ttl = os.path.join(OWL, "human", "human-build-v2.ttl")
    a = put(os.path.join(HUMAN, "extension.ttl"), ttl)
    counts, b = convert(ttl, os.path.join(OWL, "human", "human-build-v2.owl"))
    data = os.path.join(ROOT, "results", "work_r2", "human", "human", "tdb_data.ttl")
    c = put(data, os.path.join(OWL, "human", "human-build-v2_data.ttl"))
    n_data = len(rdflib.Graph().parse(data, format="turtle"))
    rows.append(("human-build-v2", f"commit {commit}", a, b, counts, f"data: {c}, {n_data} triples"))
    for size in SIZES:
        for seed in SEEDS:
            b_id = f"qwen3.5-{size}-r2-s{seed}"
            src = os.path.join(ROOT, "builds", b_id, "extension.ttl")
            run = os.path.join(ROOT, "builds", b_id, "run.json")
            status = json.load(open(run, encoding="utf-8")).get("final_status") if os.path.exists(run) else None
            if not os.path.exists(src) or os.path.getsize(src) == 0:
                rows.append((b_id, status, "no extension.ttl", "", None, ""))
                continue
            ttl = os.path.join(OWL, "llm", b_id + ".ttl")
            a = put(src, ttl)
            counts, b = convert(ttl, os.path.join(OWL, "llm", b_id + ".owl"))
            rows.append((b_id, status, a, b, counts, ""))
    for r in rows:
        print(" | ".join(str(x) for x in r))


if __name__ == "__main__":
    main()
