"""
Score one build on validity (A), accuracy (B) and LLM traversability (C).

    python slm/evaluate.py qwen3.5-9b-s1
    python slm/evaluate.py human --build-dir /scratch/$USER/human-build/builds/human
    python slm/evaluate.py qwen3.5-9b-r2-s1 --round 2      # twelve questions, round 2 base graph

Round 1 (the default) scores six questions (S1, T1, T2, T3, B1, B2) on base/maine_base.nt.gz and
writes results/metrics/. Round 2 computes the same six in the same way and adds S2, S3, T4, B3, B4
and B5; it uses base/maine_base_r2.nt.gz and writes results/metrics_r2/ (work files in
results/work_r2/), so nothing of round 1 is overwritten.

The build's two files are copied to results/work/<builder>/<builder>/ and everything runs there,
so nothing is written into builds/ or into the human worktree. Every expected value comes from
loader/tdb_pfas.csv, build_pack/substance_crosswalk.csv and the base graph, never from a build.
Output: results/metrics/<builder>.json. The definitions of the metrics are in results/RESULTS.md
(round 2: results/metrics_r2/<builder>.json and results/RESULTS_r2.md).
"""
import argparse
import csv
import gzip
import json
import os
import shutil
import statistics
import sys
import time
from collections import defaultdict
from decimal import Decimal, InvalidOperation

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate  # noqa: E402
from common import BUILDS, ROOT  # noqa: E402

RESULTS = os.path.join(ROOT, "results")
BASE_NT = os.path.join(ROOT, "base", "maine_base.nt.gz")
BASE_NT_R2 = os.path.join(ROOT, "base", "maine_base_r2.nt.gz")     # round 2: adds facilities, industries, streams
TDB_CSV = os.path.join(ROOT, "loader", "tdb_pfas.csv")
CROSSWALK = os.path.join(ROOT, "build_pack", "substance_crosswalk.csv")

RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
OWL = "http://www.w3.org/2002/07/owl#"
SKOS = "http://www.w3.org/2004/02/skos/core#"
XSD = "http://www.w3.org/2001/XMLSchema#"
COSO = "http://w3id.org/coso/v1/contaminoso#"
DSSTOX = "http://w3id.org/DSSTox/v1/"
EGAD = "http://w3id.org/sawgraph/v1/me-egad#"
KWG = "http://stko-kwg.geog.ucsb.edu/lod/ontology/"
UNIT = "http://qudt.org/vocab/unit/"
LABEL_PROPS = (RDFS + "label", SKOS + "prefLabel")
NUMERIC_TYPES = {XSD + t for t in ("decimal", "integer", "double", "float", "int", "long", "short",
                                   "nonNegativeInteger", "positiveInteger", "negativeInteger",
                                   "nonPositiveInteger", "unsignedInt", "unsignedLong", "byte")}
PFOS_SAWGRAPH = DSSTOX + "DTXSID3031864"       # competency_questions.md, "PFOS / PFOA in SAWGraph"
CUMBERLAND = "https://datacommons.org/browser/geoId/23005"
MCL_NG_L = 4.0
TO_NG_PER_L = {UNIT + "NanoGM-PER-L": 1.0, UNIT + "MicroGM-PER-L": 1e3, UNIT + "MilliGM-PER-L": 1e6,
               UNIT + "PicoGM-PER-L": 1e-3}
MAX_HOPS = 6
G_BASE, G_COSO, G_EXT, G_TDB = "urn:g:base", "urn:g:contaminoso", "urn:g:extension", "urn:g:tdb"

# Round 2 (competency_questions.md, the six added questions)
KENNEBEC = "https://datacommons.org/browser/geoId/23011"
KENNEBEC_COUNTY = "http://stko-kwg.geog.ucsb.edu/lod/resource/administrativeRegion.USA.23011"
FRS = "http://w3id.org/fio/v1/epa-frs#"
FIO = "http://w3id.org/fio/v1/fio#"
NAICS = "http://w3id.org/fio/v1/naics#"
NAICS_PAPER = NAICS + "NAICS-322"
HYF = "https://www.opengis.net/def/schema/hy_features/hyf/"
S2_CELL = "s2.level13"
GAC = "Granular Activated Carbon"
B3_MAX_HOPS = 12      # see results/RESULTS_r2.md: B3's own route is longer than MAX_HOPS


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def dec(text):
    try:
        return Decimal(text.strip())
    except (InvalidOperation, AttributeError):
        return None


# ---------------- expected answers from the source rows ----------------

def tdb_expected(rows, crosswalk):
    forms_iris = {r["tdb_form"]: r["sawgraph_substances"].split() for r in crosswalk}
    pfoa_ix = [r for r in rows if r["form_of_contaminant"] == "PFOA" and r["treatmentProcess"] == "Ion Exchange"
               and r["scale"] == "Full" and r["removal_type"] == "Percent Removal" and dec(r["removal_value"]) is not None]
    best = max((dec(r["removal_value"]) for r in pfoa_ix), default=None)
    return {
        "forms_iris": forms_iris,
        "T1": sorted({r["treatmentProcess"] for r in rows if r["form_of_contaminant"] == "PFOS" and r["removal_raw"].strip()}),
        "T2_value": best,
        "T2_refs": sorted({r["reference_number"] for r in pfoa_ix if dec(r["removal_value"]) == best}),
        "T3": sorted({r["form_of_contaminant"] for r in rows if r["treatmentProcess"] == "Granular Activated Carbon"
                      and r["scale"] == "Full" and r["water"] == "Ground Water" and r["form_of_contaminant"]}),
        "B1": sorted({r["treatmentProcess"] for r in rows if r["form_of_contaminant"] == "PFOS" and r["scale"] == "Full"
                      and r["removal_type"] == "Percent Removal" and dec(r["removal_value"]) is not None
                      and dec(r["removal_value"]) >= 90}),
    }


def base_expected(store):
    """S1 wells and the substances detected in Maine groundwater, from the base graph only."""
    q1 = """
PREFIX coso: <%s> PREFIX kwg: <%s>
SELECT ?well ?v ?u WHERE { GRAPH <%s> {
  ?well coso:ofFeatureType <%sfeatureType.PWSW> ; kwg:sfWithin ?town .
  FILTER(STRSTARTS(STR(?town), "%s"))
  ?obs coso:observedAtSamplePoint ?well ; coso:ofDSSToxSubstance <%s> ; coso:hasResult ?r .
  ?r coso:measurementValue ?v . FILTER(isNumeric(?v))
  OPTIONAL { ?r coso:measurementUnit ?u } } }""" % (COSO, KWG, G_BASE, EGAD, CUMBERLAND, PFOS_SAWGRAPH)
    wells, no_unit, other_unit = set(), 0, defaultdict(int)
    for sol in store.query(q1):
        unit = sol["u"].value if sol["u"] is not None else None
        if unit is None:
            no_unit += 1
            continue
        if unit not in TO_NG_PER_L:
            other_unit[unit] += 1
            continue
        if float(sol["v"].value) * TO_NG_PER_L[unit] > MCL_NG_L:
            wells.add(sol["well"].value)
    q2 = """
PREFIX coso: <%s>
SELECT DISTINCT ?sub WHERE { GRAPH <%s> {
  ?s coso:sampleOfMaterialType <%ssampleMaterialType.GW> .
  ?obs coso:analyzedSample ?s ; coso:ofDSSToxSubstance ?sub ; coso:hasResult ?r .
  ?r coso:measurementValue ?v . FILTER(isNumeric(?v)) } }""" % (COSO, G_BASE, EGAD)
    detected = sorted(sol["sub"].value for sol in store.query(q2))
    q3 = """PREFIX kwg: <%s> SELECT DISTINCT ?town WHERE { GRAPH <%s> { ?p kwg:sfWithin ?town .
  FILTER(STRSTARTS(STR(?town), "%s")) } }""" % (KWG, G_BASE, CUMBERLAND)
    towns = sorted(sol["town"].value for sol in store.query(q3))
    return {"S1_wells": sorted(wells), "S1_numeric_results_without_unit": no_unit,
            "S1_results_in_other_units": dict(other_unit), "cumberland_towns": towns,
            "gw_detected_substances": detected}


# ---------------- the combined graph as an undirected adjacency ----------------

class Combined:
    """All triples of the store as an undirected graph over RDF terms (IRIs, blank nodes, literals)."""

    def __init__(self, store):
        import pyoxigraph as ox
        ids, src, dst, kind = {}, [], [], []
        self.literal_by_value = defaultdict(list)     # lexical value -> literal node ids
        self.numeric = []                             # (node id, Decimal)
        self.labelled = defaultdict(list)             # label text -> ids of nodes carrying that label
        self.has_label = set()

        def nid(term):
            key = str(term)
            i = ids.get(key)
            if i is None:
                i = len(ids)
                ids[key] = i
                if isinstance(term, ox.Literal):
                    self.literal_by_value[term.value].append(i)
                    if term.datatype.value in NUMERIC_TYPES:
                        d = dec(term.value)
                        if d is not None:
                            self.numeric.append((i, d))
            return i

        onto_graphs = {G_COSO, G_EXT}
        for q in store.quads_for_pattern(None, None, None, None):
            s, o = nid(q.subject), nid(q.object)
            p = q.predicate.value
            src.append(s)
            dst.append(o)
            kind.append(1 if (p == RDF_TYPE or q.graph_name.value in onto_graphs) else 0)
            if p in LABEL_PROPS and isinstance(q.object, ox.Literal):
                self.labelled[q.object.value].append(s)
                self.has_label.add(s)
        self.ids = ids
        self.n = len(ids)
        self.src = np.asarray(src, dtype=np.int32)
        self.dst = np.asarray(dst, dtype=np.int32)
        self.kind = np.asarray(kind, dtype=np.int8)
        self._csr = {}

    def iri(self, iri):
        return self.ids.get("<" + iri + ">")

    def csr(self, instance_only):
        """Undirected CSR. instance_only drops rdf:type edges and the ontology graphs' triples."""
        if instance_only not in self._csr:
            keep = self.kind == 0 if instance_only else np.ones(len(self.src), dtype=bool)
            a = np.concatenate([self.src[keep], self.dst[keep]])
            b = np.concatenate([self.dst[keep], self.src[keep]])
            order = np.argsort(a, kind="stable")
            a, b = a[order], b[order]
            indptr = np.zeros(self.n + 1, dtype=np.int64)
            np.add.at(indptr, a + 1, 1)
            self._csr[instance_only] = (np.cumsum(indptr), b)
        return self._csr[instance_only]

    def bfs(self, starts, targets=None, stop="all", instance_only=False, max_hops=None):
        """Multi-source BFS up to MAX_HOPS (or max_hops). Returns the distance array (-1 = not reached).

        targets: list of sets of node ids. stop='all' ends once every set has been reached,
        stop='any' once one has.
        """
        indptr, indices = self.csr(instance_only)
        dist = np.full(self.n, -1, dtype=np.int8)
        frontier = np.unique(np.asarray(sorted(starts), dtype=np.int64))
        if len(frontier) == 0:
            return dist
        dist[frontier] = 0
        tsets = [np.asarray(sorted(t), dtype=np.int64) for t in (targets or []) if t]

        def done():
            if not tsets:
                return False
            hit = [bool((dist[t] >= 0).any()) for t in tsets]
            return all(hit) if stop == "all" else any(hit)

        for depth in range(1, (max_hops or MAX_HOPS) + 1):
            if done():
                break
            starts_, ends_ = indptr[frontier], indptr[frontier + 1]
            counts = ends_ - starts_
            total = int(counts.sum())
            if total == 0:
                break
            idx = np.repeat(starts_ - np.concatenate(([0], np.cumsum(counts)[:-1])), counts) + np.arange(total)
            nb = np.unique(indices[idx])
            nb = nb[dist[nb] < 0]
            if len(nb) == 0:
                break
            dist[nb] = depth
            frontier = nb
        return dist

    # --- node sets for values ---
    def value_nodes(self, text):
        """Nodes that stand for a string value: literals equal to it and nodes labelled with it."""
        return set(self.literal_by_value.get(text, [])) | set(self.labelled.get(text, []))

    def number_nodes(self, number, text):
        out = {i for i, d in self.numeric if d == number}
        return out | set(self.literal_by_value.get(text, [])) | set(self.labelled.get(text, []))

    def labelled_nodes(self, text):
        return set(self.labelled.get(text, []))


def summarise(dists):
    """dists: list of hop counts or None (not reached)."""
    reached = [d for d in dists if d is not None]
    return {"answers": len(dists), "reached": len(reached),
            "share_reached": round(len(reached) / len(dists), 4) if dists else None,
            "median_hops": statistics.median(reached) if reached else None,
            "hops": dists}


def min_dist(dist, nodes):
    vals = [int(dist[i]) for i in nodes if dist[i] >= 0]
    return min(vals) if vals else None


def path_metrics(cg, exp_tdb, exp_base, rows, row_nodes, instance_only):
    out = {}
    forms_iris = exp_tdb["forms_iris"]

    def compound_nodes(form):
        iris = {cg.iri(i) for i in forms_iris.get(form, [])} - {None}
        return iris | cg.value_nodes(form)

    def compound_starts(form):
        iris = {cg.iri(i) for i in forms_iris.get(form, [])} - {None}
        return iris | cg.labelled_nodes(form)

    def run(starts, answers):
        """answers: list of (name, node set). One BFS, distance to each answer."""
        dist = cg.bfs(starts, [nodes for _, nodes in answers], "all", instance_only)
        res = summarise([min_dist(dist, nodes) for _, nodes in answers])
        res["start_nodes"] = len(starts)
        res["answer_names"] = [name for name, _ in answers]
        return res

    # S1 control: Cumberland towns -> private wells with PFOS above 4.0 ng/L
    towns = {cg.iri(t) for t in exp_base["cumberland_towns"]} - {None}
    out["S1"] = run(towns, [(w, {cg.iri(w)} - {None}) for w in exp_base["S1_wells"]])
    out["S1"].pop("answer_names")          # hundreds of well IRIs; the count is enough
    out["S1"].pop("hops")
    # T1: PFOS -> processes with a reported removal result
    out["T1"] = run(compound_starts("PFOS"), [(p, cg.value_nodes(p)) for p in exp_tdb["T1"]])
    # T2: PFOA -> the maximum removal value (Ion Exchange, Full) and its reference number(s)
    t2 = []
    if exp_tdb["T2_value"] is not None:
        t2.append(("removal_value=" + str(exp_tdb["T2_value"]), cg.number_nodes(exp_tdb["T2_value"], str(exp_tdb["T2_value"]))))
        t2 += [("reference_number=" + r, cg.value_nodes(r)) for r in exp_tdb["T2_refs"]]
    out["T2"] = run(compound_starts("PFOA"), t2)
    # T3: "Granular Activated Carbon" -> the forms with Full + Ground Water rows
    out["T3"] = run(cg.value_nodes("Granular Activated Carbon"), [(f, compound_nodes(f)) for f in exp_tdb["T3"]])
    # B1: the S1 wells -> processes with a Full-scale PFOS row at >= 90 % removal
    wells = {cg.iri(w) for w in exp_base["S1_wells"]} - {None}
    out["B1"] = run(wells, [(p, cg.value_nodes(p)) for p in exp_tdb["B1"]])
    # B2: each substance detected in Maine groundwater that has TDB rows -> any node made from a
    # row with its form (other than the substance itself)
    iri_forms = defaultdict(set)
    for form, iris in forms_iris.items():
        for i in iris:
            iri_forms[i].add(form)
    form_rows = defaultdict(list)
    for r in rows:
        form_rows[r["form_of_contaminant"]].append(r["row_id"])
    hops, names = [], []
    for sub in exp_base["gw_detected_substances"]:
        forms = iri_forms.get(sub)
        if not forms:
            continue                      # no TDB rows for this substance
        start = cg.iri(sub)
        targets = set()
        for form in forms:
            for rid in form_rows[form]:
                for n in row_nodes.get(rid, []):
                    targets.add(cg.iri(n))
        targets -= {None, start}
        names.append(sub.rsplit("/", 1)[1])
        if start is None or not targets:
            hops.append(None)
            continue
        dist = cg.bfs({start}, [targets], "any", instance_only)
        hops.append(min_dist(dist, targets))
    out["B2"] = summarise(hops)
    out["B2"]["answer_names"] = names
    return out

# ---------------- round 2: the six added questions (S2, S3, T4, B3, B4, B5) ----------------

def short(iri):
    return iri.rsplit("/", 1)[1].rsplit("#", 1)[-1]


def tdb_expected_r2(rows):
    """T4: processes whose reported GenX removal results are all at bench scale."""
    scales = defaultdict(set)
    for r in rows:
        if r["form_of_contaminant"] == "GenX" and r["removal_raw"].strip():
            scales[r["treatmentProcess"]].add(r["scale"])
    return {"T4": sorted(p for p, sc in scales.items() if sc == {"Bench"}),
            "T4_scales_per_process": {p: sorted(sc) for p, sc in sorted(scales.items())}}


def base_expected_r2(store, rows, crosswalk):
    """Expected values of S2, S3, B3, B4 and B5, from the base graph, the TDB rows and the crosswalk."""
    pre = "PREFIX coso: <%s> PREFIX kwg: <%s> PREFIX fio: <%s> PREFIX frs: <%s> PREFIX hyf: <%s>\n" % (
        COSO, KWG, FIO, FRS, HYF)
    numeric = "?r coso:measurementValue ?v . FILTER(isNumeric(?v))"
    pwsw = "?p coso:ofFeatureType <%sfeatureType.PWSW> ." % EGAD

    def select(body, head="*"):
        return list(store.query(pre + "SELECT %s WHERE { GRAPH <%s> { %s } }" % (head, G_BASE, body)))

    def pairs(body, a, b):
        return [(x[a].value, x[b].value) for x in select(body, "DISTINCT ?%s ?%s" % (a, b))]

    iri_forms = defaultdict(set)
    for r in crosswalk:
        for i in r["sawgraph_substances"].split():
            iri_forms[i].add(r["tdb_form"])
    form_rows = defaultdict(list)
    for r in rows:
        form_rows[r["form_of_contaminant"]].append(r)

    def sub_rows(sub):
        return [r for form in iri_forms.get(sub, ()) for r in form_rows.get(form, [])]

    def removes_90(r):
        v = dec(r["removal_value"])
        return r["scale"] == "Full" and r["removal_type"] == "Percent Removal" and v is not None and v >= 90

    out = {}

    # ---- S2: distinct substances detected in groundwater samples at sample points in a Kennebec town ----
    in_kennebec = '?p kwg:sfWithin ?town . FILTER(STRSTARTS(STR(?town), "%s"))' % KENNEBEC
    gw = "?s coso:sampleOfMaterialType <%ssampleMaterialType.GW> ." % EGAD
    out["S2_substances"] = sorted(x["sub"].value for x in select(
        in_kennebec + " ?obs coso:observedAtSamplePoint ?p ; coso:analyzedSample ?s ; coso:ofDSSToxSubstance ?sub ; "
        "coso:hasResult ?r . " + gw + " " + numeric, "DISTINCT ?sub"))
    # the same with the sample's own sample point (coso:fromSamplePoint), as a cross-check
    out["S2_substances_via_fromSamplePoint"] = len(select(
        in_kennebec + " ?s coso:fromSamplePoint ?p . " + gw + " ?obs coso:analyzedSample ?s ; "
        "coso:ofDSSToxSubstance ?sub ; coso:hasResult ?r . " + numeric, "DISTINCT ?sub"))
    out["kennebec_towns"] = sorted(x["town"].value for x in select(in_kennebec, "DISTINCT ?town"))

    # ---- S3: EPA PFAS facilities in Kennebec County and their industries ----
    fac = {x["f"].value: set() for x in select(
        "?f a frs:EPA-PFAS-Facility ; kwg:sfWithin <%s> ." % KENNEBEC_COUNTY, "DISTINCT ?f")}
    for f, i in pairs("?f a frs:EPA-PFAS-Facility ; kwg:sfWithin <%s> ; fio:ofIndustry ?i ." % KENNEBEC_COUNTY, "f", "i"):
        if i.startswith(NAICS):
            fac[f].add(i)
    out["S3_facilities"] = {f: sorted(i) for f, i in sorted(fac.items())}

    # ---- B3: surface-water detections downstream of paper manufacturing facilities ----
    children = defaultdict(set)
    for c, parent in pairs("?c fio:subcodeOf ?parent .", "c", "parent"):
        children[parent].add(c)
    paper_codes, stack = {NAICS_PAPER}, [NAICS_PAPER]         # NAICS 322 and every code below it
    while stack:
        for c in children.get(stack.pop(), ()):
            if c not in paper_codes:
                paper_codes.add(c)
                stack.append(c)
    paper_fac = sorted({f for f, i in pairs("?f a frs:FRS-Facility ; fio:ofIndustry ?i .", "f", "i") if i in paper_codes})
    facilities = {x["f"].value for x in select("?f a frs:FRS-Facility .", "DISTINCT ?f")}
    fac_cells, point_cells = defaultdict(set), defaultdict(set)
    for n, c in pairs('?n kwg:sfWithin ?c . FILTER(CONTAINS(STR(?c), "%s"))' % S2_CELL, "n", "c"):
        (fac_cells if n in facilities else point_cells)[n].add(c)
    cell_paths, path_cells = defaultdict(set), defaultdict(set)
    for fp, c in pairs("?fp kwg:sfCrosses ?c .", "fp", "c"):
        cell_paths[c].add(fp)
        path_cells[fp].add(c)
    down = defaultdict(set)
    for a, b in pairs("?a hyf:downstreamFlowPath ?b .", "a", "b"):
        down[a].add(b)
    start_cells = {c for f in paper_fac for c in fac_cells.get(f, ())}
    start_paths = {fp for c in start_cells for fp in cell_paths.get(c, ())}
    reach, stack = set(start_paths), list(start_paths)        # hyf:downstreamFlowPath, any number of times
    while stack:
        for d in down.get(stack.pop(), ()):
            if d not in reach:
                reach.add(d)
                stack.append(d)
    reach_cells = {c for fp in reach for c in path_cells.get(fp, ())}
    points = {p for p, cells in point_cells.items() if cells & reach_cells}
    sw = pairs("?s coso:sampleOfMaterialType <%ssampleMaterialType.SW> . ?obs coso:analyzedSample ?s ; "
               "coso:observedAtSamplePoint ?p ; coso:ofDSSToxSubstance ?sub ; coso:hasResult ?r . %s" % (EGAD, numeric),
               "p", "sub")
    detected = sorted({sub for p, sub in sw if p in points})
    out["B3"] = {
        "paper_industry_codes": len(paper_codes), "paper_facilities": paper_fac,
        "paper_facilities_with_s2_cell": sum(1 for f in paper_fac if fac_cells.get(f)),
        "facility_cells": len(start_cells), "flow_paths_crossing_those_cells": len(start_paths),
        "flow_paths_with_downstream": len(reach), "cells_crossed": len(reach_cells),
        "sample_points_in_those_cells": len(points),
        "sample_points_with_surface_water_detection": len({p for p, _ in sw if p in points}),
        "substances_detected": detected,
        "substances_with_tdb_rows": [s for s in detected if sub_rows(s)],
        "answer_no_full_scale_study": [s for s in detected if not any(r["scale"] == "Full" for r in sub_rows(s))],
    }

    # ---- B4: the five substances with the most detected results at private wells ----
    counts = sorted(((int(x["n"].value), int(x["no"].value), x["sub"].value) for x in select(
        pwsw + " ?obs coso:observedAtSamplePoint ?p ; coso:ofDSSToxSubstance ?sub ; coso:hasResult ?r . " + numeric
        + " } } GROUP BY ?sub #", "?sub (COUNT(DISTINCT ?r) AS ?n) (COUNT(DISTINCT ?obs) AS ?no)")),
        key=lambda t: (-t[0], t[2]))
    cut = counts[4][0] if len(counts) >= 5 else 0
    top = [c for c in counts if c[0] >= cut] if len(counts) >= 5 else counts
    b4 = []
    for n, n_obs, sub in top:
        vals = [dec(r["removal_value"]) for r in sub_rows(sub)
                if r["treatmentProcess"] == GAC and r["scale"] == "Full" and r["removal_type"] == "Percent Removal"
                and dec(r["removal_value"]) is not None]
        b4.append({"substance": sub, "detected_results": n, "detected_observations": n_obs,
                   "tdb_forms": sorted(iri_forms.get(sub, ())), "rows": len(vals),
                   "values": [str(v) for v in sorted(set(vals))],
                   "median": str(statistics.median(vals)) if vals else None})
    out["B4"] = b4
    out["B4_tie_at_rank_5"] = len(top) > 5
    out["B4_counts_rank_1_to_8"] = [{"substance": short(sub), "detected_results": n} for n, _, sub in counts[:8]]

    # ---- B5: the private well(s) with the most distinct detected substances ----
    per_well = defaultdict(set)
    for p, sub in pairs(pwsw + " ?obs coso:observedAtSamplePoint ?p ; coso:ofDSSToxSubstance ?sub ; coso:hasResult ?r . "
                        + numeric, "p", "sub"):
        per_well[p].add(sub)
    most = max((len(v) for v in per_well.values()), default=0)
    b5 = []
    for well in sorted(p for p, v in per_well.items() if len(v) == most):
        subs = sorted(per_well[well])
        with_rows = [s for s in subs if sub_rows(s)]
        procs, covered, none = None, defaultdict(int), []
        for s in with_rows:                # a process must qualify for every one of them
            ok = {r["treatmentProcess"] for r in sub_rows(s) if removes_90(r)}
            procs = ok if procs is None else procs & ok
            for p in ok:
                covered[p] += 1
            if not ok:
                none.append(s)
        b5.append({"well": well, "distinct_detected": len(subs), "substances": subs, "with_tdb_rows": with_rows,
                   "processes": sorted(procs or []),
                   # why the answer is what it is: how many of the substances each process qualifies for,
                   # and the substances for which no process has a full-scale row at 90 % or more
                   "substances_covered_per_process": dict(sorted(covered.items(), key=lambda kv: (-kv[1], kv[0]))),
                   "substances_without_a_qualifying_process": none})
    out["B5"] = b5
    out["B5_private_wells_with_a_detection"] = len(per_well)

    # names of the nodes above, from the base graph (skos:altLabel first: for substances it is the acronym)
    import pyoxigraph as ox

    def name(iri):
        for prop in (SKOS + "altLabel", RDFS + "label"):
            vals = sorted(q.object.value for q in store.quads_for_pattern(ox.NamedNode(iri), ox.NamedNode(prop), None,
                                                                          ox.NamedNode(G_BASE)))
            if vals:
                return vals[0]
        return None
    mentioned = set(out["S2_substances"]) | set(detected) | {i["substance"] for i in b4} | set(fac) | set(paper_fac)
    for item in b5:
        mentioned |= set(item["substances"]) | {item["well"]}
    for inds in fac.values():
        mentioned |= inds
    out["names"] = {short(i): name(i) for i in sorted(mentioned) if name(i)}
    return out


def path_metrics_r2(cg, exp_tdb, exp2, rows, row_nodes, instance_only):
    """The six added questions, searched the same way as the first six (see path_metrics)."""
    out = {}
    forms_iris = exp_tdb["forms_iris"]
    iri_forms = defaultdict(set)
    for form, iris in forms_iris.items():
        for i in iris:
            iri_forms[i].add(form)
    form_rows = defaultdict(list)
    for r in rows:
        form_rows[r["form_of_contaminant"]].append(r["row_id"])
    by_number = defaultdict(set)
    for i, d in cg.numeric:
        by_number[d].add(i)

    def ids(iris):
        return {cg.iri(i) for i in iris} - {None}

    def compound_starts(form):
        return ids(forms_iris.get(form, [])) | cg.labelled_nodes(form)

    def number_nodes(number):              # same node set as Combined.number_nodes, with an index
        text = str(number)
        return set(by_number.get(number, ())) | set(cg.literal_by_value.get(text, [])) | set(cg.labelled.get(text, []))

    def row_targets(sub):
        """Nodes made from the TDB rows of a substance's form(s), other than the substance itself (as B2)."""
        t = set()
        for form in iri_forms.get(sub, ()):
            for rid in form_rows[form]:
                for n in row_nodes.get(rid, []):
                    t.add(cg.iri(n))
        return t - {None, cg.iri(sub)}

    def run(starts, answers, max_hops=None):
        dist = cg.bfs(starts, [nodes for _, nodes in answers], "all", instance_only, max_hops=max_hops)
        res = summarise([min_dist(dist, nodes) for _, nodes in answers])
        res["start_nodes"] = len(starts)
        res["answer_names"] = [name for name, _ in answers]
        return res

    # S2 control: Kennebec towns -> the substances detected in groundwater samples there
    out["S2"] = run(ids(exp2["kennebec_towns"]), [(short(s), ids([s])) for s in exp2["S2_substances"]])
    # S3 control: the Kennebec County node -> each EPA PFAS facility, and for each facility that has
    # one, its industry (reached at any of the industry codes the facility is linked to)
    fac = exp2["S3_facilities"]
    answers = [(short(f), ids([f])) for f in fac]
    answers += [("industry of " + short(f), ids(inds)) for f, inds in fac.items() if inds]
    out["S3"] = run(ids([KENNEBEC_COUNTY]), answers)
    out["S3"]["facility_answers"] = len(fac)
    out["S3"]["industry_answers"] = len(answers) - len(fac)
    # T4: GenX -> the processes whose reported GenX removal results are all at bench scale
    out["T4"] = run(compound_starts("GenX"), [(p, cg.value_nodes(p)) for p in exp2["T4"]])
    # B3: the paper manufacturing facilities -> for each substance detected in surface water downstream
    # that has TDB rows, any node made from a row with its form (the B2 target). B3's own route
    # (facility, cell, flow path, cell, sample point, observation, substance, row) is longer than
    # MAX_HOPS, so the search is also run with B3_MAX_HOPS; and, as in B2, from each substance itself.
    b3 = exp2["B3"]
    starts = ids(b3["paper_facilities"])
    subs = b3["substances_with_tdb_rows"]
    targets = [row_targets(s) for s in subs]
    for key, cap in (("B3", None), ("B3_%dhops" % B3_MAX_HOPS, B3_MAX_HOPS)):
        dist = cg.bfs(starts, targets, "all", instance_only, max_hops=cap)
        res = summarise([min_dist(dist, t) if t else None for t in targets])
        res["start_nodes"] = len(starts)
        res["answer_names"] = [short(s) for s in subs]
        res["max_hops"] = cap or MAX_HOPS
        out[key] = res
    own = []
    for s, t in zip(subs, targets):
        start = cg.iri(s)
        if start is None or not t:
            own.append(None)
            continue
        own.append(min_dist(cg.bfs({start}, [t], "any", instance_only), t))
    out["B3_from_substance"] = summarise(own)          # the B2 search, over B3's substances
    out["B3_from_substance"]["answer_names"] = [short(s) for s in subs]
    # B4: each of the five substances -> the removal values of its full-scale GAC rows (one search per substance)
    hops, names = [], []
    for item in exp2["B4"]:
        start = ids([item["substance"]])
        vals = [Decimal(v) for v in item["values"]]
        if not vals:
            continue
        tsets = [number_nodes(v) for v in vals]
        dist = cg.bfs(start, tsets, "all", instance_only)
        hops += [min_dist(dist, t) for t in tsets]
        names += ["%s: %s" % (short(item["substance"]), v) for v in vals]
    out["B4"] = summarise(hops)
    out["B4"]["answer_names"] = names
    out["B4"]["substances_searched"] = sum(1 for item in exp2["B4"] if item["values"])
    # B5: each well with the most distinct detected substances -> the processes that qualify for all of them
    hops, names = [], []
    for item in exp2["B5"]:
        answers = [(p, cg.value_nodes(p)) for p in item["processes"]]
        if not answers:
            continue
        dist = cg.bfs(ids([item["well"]]), [t for _, t in answers], "all", instance_only)
        hops += [min_dist(dist, t) for _, t in answers]
        names += ["%s: %s" % (short(item["well"]), p) for p, _ in answers]
    out["B5"] = summarise(hops)
    out["B5"]["answer_names"] = names
    out["B5"]["wells"] = len(exp2["B5"])
    return out


def expected_summary_r2(exp2):
    """The round 2 expected values as they go into the metrics file."""
    b3 = exp2["B3"]
    return {
        "kennebec_towns": len(exp2["kennebec_towns"]),
        "S2_distinct_substances": len(exp2["S2_substances"]),
        "S2_distinct_substances_via_fromSamplePoint": exp2["S2_substances_via_fromSamplePoint"],
        "S2_substances": [short(s) for s in exp2["S2_substances"]],
        "S3_facilities": len(exp2["S3_facilities"]),
        "S3_facilities_with_industry": sum(1 for v in exp2["S3_facilities"].values() if v),
        "S3_distinct_industries": len({i for v in exp2["S3_facilities"].values() for i in v}),
        "S3": {short(f): [short(i) for i in inds] for f, inds in exp2["S3_facilities"].items()},
        "T4": exp2["T4"], "T4_scales_per_process": exp2["T4_scales_per_process"],
        "B3": dict({k: v for k, v in b3.items() if isinstance(v, int)},
                   paper_facilities=len(b3["paper_facilities"]),
                   substances_detected=[short(s) for s in b3["substances_detected"]],
                   substances_with_tdb_rows=[short(s) for s in b3["substances_with_tdb_rows"]],
                   answer_no_full_scale_study=[short(s) for s in b3["answer_no_full_scale_study"]]),
        "B4": [dict(item, substance=short(item["substance"])) for item in exp2["B4"]],
        "B4_tie_at_rank_5": exp2["B4_tie_at_rank_5"], "B4_counts_rank_1_to_8": exp2["B4_counts_rank_1_to_8"],
        "B5": [dict(item, well=short(item["well"]), substances=[short(s) for s in item["substances"]],
                    with_tdb_rows=[short(s) for s in item["with_tdb_rows"]],
                    substances_without_a_qualifying_process=[short(s) for s in item["substances_without_a_qualifying_process"]])
               for item in exp2["B5"]],
        "B5_private_wells_with_a_detection": exp2["B5_private_wells_with_a_detection"],
        "B3_paper_facilities": [short(f) for f in b3["paper_facilities"]],
        "names": exp2["names"],
    }


# ---------------- A. valid ----------------

def term_counts(ext, given, mapping):
    from rdflib import URIRef
    from rdflib.namespace import OWL as OWLNS, RDF, RDFS as RDFSNS
    given_subjects = {s for s in given.subjects() if isinstance(s, URIRef)}

    def new(kinds):
        return {s for k in kinds for s in ext.subjects(RDF.type, k) if isinstance(s, URIRef) and s not in given_subjects}
    classes = new([OWLNS.Class, RDFSNS.Class])
    obj = new([OWLNS.ObjectProperty])
    data = new([OWLNS.DatatypeProperty])
    ann = new([OWLNS.AnnotationProperty])
    onts = set(ext.subjects(RDF.type, OWLNS.Ontology))
    meta = (str(OWLNS), str(RDFSNS), str(RDF))
    individuals = set()
    for s, _, t in ext.triples((None, RDF.type, None)):
        if not isinstance(s, URIRef) or s in classes | obj | data | ann | onts or s in given_subjects:
            continue
        if t == OWLNS.NamedIndividual or not str(t).startswith(meta):
            individuals.add(s)
    used = {t for triple in ext for t in triple if isinstance(t, URIRef)}
    if mapping:
        given_prefixes = mapping.get("prefixes") if isinstance(mapping.get("prefixes"), dict) else {}
        prefixes = dict(loader_prefixes(), **{k: v for k, v in given_prefixes.items() if isinstance(v, str)})
        nodes = mapping.get("nodes") if isinstance(mapping.get("nodes"), list) else []
        for n in nodes:
            if not isinstance(n, dict):
                continue
            cls = n.get("class")
            values = n.get("values") if isinstance(n.get("values"), list) else []
            links = n.get("links") if isinstance(n.get("links"), list) else []
            curies = (cls if isinstance(cls, list) else [cls]) + [v.get("property") for v in values if isinstance(v, dict)]
            for ln in links:
                if isinstance(ln, dict):
                    curies.append(ln.get("property"))
                    curies += list((ln.get("map") or {}).values()) if isinstance(ln.get("map"), dict) else []
            for c in curies:
                iri = expand(c, prefixes)
                if iri:
                    used.add(URIRef(iri))
    reused = sorted(str(t) for t in used & given_subjects)
    terms = classes | obj | data
    with_label = sum(1 for t in terms if (t, RDFSNS.label, None) in ext)
    with_comment = sum(1 for t in terms if (t, RDFSNS.comment, None) in ext)
    return {
        "new_classes": len(classes), "new_object_properties": len(obj), "new_datatype_properties": len(data),
        "new_annotation_properties": len(ann), "new_individuals": len(individuals),
        "contaminoso_terms_reused": len(reused), "contaminoso_terms_reused_list": reused,
        "new_classes_and_properties": len(terms),
        "share_new_terms_with_label": round(with_label / len(terms), 4) if terms else None,
        "share_new_terms_with_comment": round(with_comment / len(terms), 4) if terms else None,
    }


def loader_prefixes():
    return {"rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#", "rdfs": RDFS, "owl": OWL, "xsd": XSD,
            "skos": SKOS, "dcterms": "http://purl.org/dc/terms/"}


def expand(curie, prefixes):
    if not isinstance(curie, str) or not curie:
        return None
    if curie.startswith("<") and curie.endswith(">"):
        return curie[1:-1]
    if curie.startswith(("http://", "https://")):
        return curie
    if ":" not in curie:
        return None
    p, local = curie.split(":", 1)
    return prefixes[p] + local if p in prefixes else None


# ---------------- B. accurate ----------------

def accuracy(rows, crosswalk, tdb, ext, row_nodes):
    """Recall of 5 source facts over the fixed 200-row sample."""
    from rdflib import Literal, URIRef
    from rdflib.namespace import RDFS as RDFSNS, SKOS as SKOSNS
    forms_iris = {r["tdb_form"]: set(r["sawgraph_substances"].split()) for r in crosswalk}
    und, out_edges = defaultdict(set), defaultdict(set)
    for s, _, o in tdb:
        und[s].add(o)
        out_edges[s].add(o)
        if not isinstance(o, Literal):
            und[o].add(s)                      # literals are leaves: no hop through a shared literal
    labels = defaultdict(set)
    for g in (tdb, ext):
        for prop in (RDFSNS.label, SKOSNS.prefLabel):
            for s, _, o in g.triples((None, prop, None)):
                labels[s].add(str(o).strip())

    def hood(start, edges):
        seen, frontier = set(start), set(start)
        for _ in range(2):
            nxt = set()
            for n in frontier:
                if isinstance(n, Literal):
                    continue
                nxt |= edges.get(n, set())
            frontier = nxt - seen
            seen |= frontier
        return seen

    by_id = {r["row_id"]: r for r in rows}
    sample = validate.sample_row_ids(len(rows))
    facts = ("compound", "process", "removal_value", "scale", "water")
    tally = {mode: {f: [0, 0] for f in facts} for mode in ("spec", "strict")}
    for rid in sample:
        row = by_id[rid]
        start = {URIRef(n) for n in row_nodes.get(rid, [])}
        for mode, edges in (("spec", und), ("strict", out_edges)):
            nodes = hood(start, edges)
            iris = {str(n) for n in nodes if isinstance(n, URIRef)}
            texts = {str(n).strip() for n in nodes if isinstance(n, Literal)}
            for n in nodes:
                texts |= labels.get(n, set())
            numbers = set()
            for n in nodes:
                if isinstance(n, Literal) and n.datatype is not None and str(n.datatype) in NUMERIC_TYPES:
                    d = dec(str(n))
                    if d is not None:
                        numbers.add(d)
            checks = {}
            form = row["form_of_contaminant"]
            if form:
                checks["compound"] = bool(forms_iris.get(form, set()) & iris) or form in texts
            checks["process"] = row["treatmentProcess"] in texts
            if dec(row["removal_value"]) is not None:
                checks["removal_value"] = dec(row["removal_value"]) in numbers
            for col in ("scale", "water"):
                if row[col]:
                    checks[col] = row[col] in texts
            for f, ok in checks.items():
                tally[mode][f][1] += 1
                tally[mode][f][0] += int(ok)
    out = {"sample_rows": len(sample), "sample_seed": validate.CONFIG["sample_seed"]}
    for mode in tally:
        found = sum(v[0] for v in tally[mode].values())
        total = sum(v[1] for v in tally[mode].values())
        out[mode] = {"overall": round(found / total, 4) if total else None,
                     **{f: {"found": v[0], "applicable": v[1], "recall": round(v[0] / v[1], 4) if v[1] else None}
                        for f, v in tally[mode].items()}}
    return out


def fits_datatype(text, dt):
    text = text.strip()
    name = dt[len(XSD):] if dt.startswith(XSD) else dt
    try:
        if name in ("string", "normalizedString", "token") or dt in (RDFS + "Literal",):
            return True
        if name in ("decimal",):
            Decimal(text)
            return "e" not in text.lower()
        if name in ("double", "float"):
            float(text)
            return True
        if name in ("integer", "int", "long", "short"):
            int(text)
            return text.lstrip("+-").isdigit()
        if name in ("nonNegativeInteger", "positiveInteger", "unsignedInt"):
            return text.isdigit() and (name != "positiveInteger" or int(text) > 0)
        if name == "gYear":
            return len(text) == 4 and text.isdigit()
        if name == "boolean":
            return text in ("true", "false", "0", "1")
    except (InvalidOperation, ValueError):
        return False
    return None       # a range this check does not know how to test


def mis_assignment(mapping, rows, ext, given):
    """Two columns on one property; a column on a property whose rdfs:range does not fit its values."""
    from rdflib import URIRef
    from rdflib.namespace import OWL as OWLNS, RDF, RDFS as RDFSNS
    prefixes = dict(loader_prefixes(), **(mapping.get("prefixes") or {}))
    both = ext + given
    prop_cols = defaultdict(set)
    range_misfits = []
    for n in mapping.get("nodes") or []:
        for v in n.get("values") or []:
            prop, col = expand(v.get("property"), prefixes), v.get("column")
            if not prop or not col:
                continue
            prop_cols[prop].add(col)
            cells = [r[col] for r in rows if r.get(col, "").strip()]
            for rng in both.objects(URIRef(prop), RDFSNS.range):
                rng = str(rng)
                if rng.startswith(XSD) or rng == RDFS + "Literal":
                    fit = [fits_datatype(c, rng) for c in cells]
                    if fit and fit[0] is None:
                        continue
                    bad = sum(1 for f in fit if not f)
                    if bad:
                        range_misfits.append({"node": n.get("id"), "column": col, "property": v.get("property"),
                                              "range": rng, "cells_not_fitting": bad, "cells": len(cells)})
                else:   # a class as the range of a property that receives literal values
                    range_misfits.append({"node": n.get("id"), "column": col, "property": v.get("property"),
                                          "range": rng, "cells_not_fitting": len(cells), "cells": len(cells),
                                          "note": "range is not a datatype"})
        for ln in n.get("links") or []:
            prop, col = expand(ln.get("property"), prefixes), ln.get("column")
            if not prop or not col or not isinstance(ln.get("map"), dict):
                continue
            prop_cols[prop].add(col)
            ranges = {str(x) for x in both.objects(URIRef(prop), RDFSNS.range)}
            for rng in ranges:
                if rng.startswith(XSD) or rng == RDFS + "Literal":
                    n_cells = sum(1 for r in rows if r.get(col, "") in ln["map"])
                    range_misfits.append({"node": n.get("id"), "column": col, "property": ln.get("property"),
                                          "range": rng, "cells_not_fitting": n_cells, "cells": n_cells,
                                          "note": "range is a datatype but the values are individuals"})
                    continue
                supers = {URIRef(rng)} | set(both.transitive_subjects(RDFSNS.subClassOf, URIRef(rng)))
                bad_cells = 0
                for cell, ind in ln["map"].items():
                    iri = expand(ind, prefixes)
                    types = set(both.objects(URIRef(iri), RDF.type)) - {OWLNS.NamedIndividual} if iri else set()
                    if types and not (types & supers):
                        bad_cells += sum(1 for r in rows if r.get(col, "") == cell)
                if bad_cells:
                    range_misfits.append({"node": n.get("id"), "column": col, "property": ln.get("property"),
                                          "range": rng, "cells_not_fitting": bad_cells,
                                          "cells": sum(1 for r in rows if r.get(col, "") in ln["map"]),
                                          "note": "mapped individuals are not typed with the range class"})
    shared = {p: sorted(c) for p, c in prop_cols.items() if len(c) > 1}
    return {"properties_with_two_or_more_columns": len(shared), "properties_with_two_or_more_columns_detail": shared,
            "column_property_range_misfits": len(range_misfits), "column_property_range_misfits_detail": range_misfits}


# ---------------- join ----------------

def join_metric(rows, crosswalk, tdb, row_nodes):
    from rdflib import URIRef
    forms_iris = {r["tdb_form"]: set(r["sawgraph_substances"].split()) for r in crosswalk}
    total = linked = 0
    for r in rows:
        iris = forms_iris.get(r["form_of_contaminant"], set())
        if not iris:
            continue
        total += 1
        nodes = set(row_nodes.get(r["row_id"], []))
        present = iris & nodes
        others = nodes - iris
        ok = False
        for i in present:
            if not others:
                ok = True          # the substance node itself carries the row's data
                break
            for o in others:
                if (URIRef(o), None, URIRef(i)) in tdb or (URIRef(i), None, URIRef(o)) in tdb:
                    ok = True
                    break
            if ok:
                break
        linked += int(ok)
    return {"rows_whose_compound_has_crosswalk_iris": total, "rows_linked_to_them": linked,
            "share": round(linked / total, 4) if total else None}


# ---------------- main ----------------

def evaluate(builder, build_dir, round_no=1, work_root=None):
    from rdflib import Graph
    import pyoxigraph as ox
    t_start = time.time()
    work_root = work_root or os.path.join(RESULTS, "work" if round_no == 1 else "work_r2")
    base_nt = BASE_NT if round_no == 1 else BASE_NT_R2
    work = os.path.join(work_root, builder, builder)
    os.makedirs(work, exist_ok=True)
    present = {}
    for name in ("extension.ttl", "mapping.json"):
        src = os.path.join(build_dir, name)
        present[name] = os.path.exists(src)
        if present[name]:
            shutil.copyfile(src, os.path.join(work, name))

    m = {"builder": builder, "build_dir": build_dir, "evaluated": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
         "files_present": present}
    if round_no != 1:
        m["round"] = round_no
        m["base_graph"] = base_nt
        m["work_dir"] = work
    run_path = os.path.join(build_dir, "run.json")
    if os.path.exists(run_path):
        with open(run_path, encoding="utf-8") as f:
            run = json.load(f)
        m["run"] = {k: run.get(k) for k in ("model", "model_commit", "seed", "final_status", "attempts_used",
                                             "vllm_version", "gpu", "sampling", "max_tokens", "max_model_len")}
        m["run"]["output_tokens_total"] = sum(a.get("output_tokens") or 0 for a in run.get("attempts", []))
        m["run"]["generation_seconds_total"] = round(sum(a.get("generation_seconds") or 0 for a in run.get("attempts", [])), 1)
        m["run"]["errors_per_attempt"] = [len(a.get("errors", [])) for a in run.get("attempts", [])]
        m["run"]["finish_reasons"] = [a.get("finish_reason") for a in run.get("attempts", [])]

    # ---- A. valid ----
    A = {"attempts_used": (m.get("run") or {}).get("attempts_used")}
    ext = mapping = None
    if present["extension.ttl"]:
        try:
            ext = Graph()
            ext.parse(os.path.join(work, "extension.ttl"), format="turtle")
            A["extension_parses"] = True
        except Exception as e:
            ext = None
            A["extension_parses"] = False
            A["extension_parse_error"] = str(e).strip()[:500]
    else:
        A["extension_parses"] = False
    if present["mapping.json"]:
        try:
            with open(os.path.join(work, "mapping.json"), encoding="utf-8") as f:
                mapping = json.load(f)
            A["mapping_parses"] = True
        except Exception as e:
            A["mapping_parses"] = False
            A["mapping_parse_error"] = str(e)[:300]
    else:
        A["mapping_parses"] = False
    A["parses"] = bool(A["extension_parses"] and A["mapping_parses"])
    code, errs, warns, _ = validate.run_loader(work, check_only=True)
    A["loader_errors"] = len(errs)
    A["loader_error_lines"] = errs
    A["loader_warnings"] = warns
    loadable = code == 0
    if loadable:
        code2, errs2, warns2, _ = validate.run_loader(work, check_only=False)
        loadable = code2 == 0
        A["load_warnings"] = warns2
    A["loads"] = loadable
    given = Graph()
    for path in validate.ONTOLOGIES:
        given.parse(path, format="turtle")
    if ext is not None:
        A.update(term_counts(ext, given, mapping if isinstance(mapping, dict) else None))
    if loadable:
        res = validate.reason(work)
        A["hermit"] = res
        A["consistent"] = {"consistent": True, "inconsistent": False}.get(res["status"])
        A["consistent_status"] = res["status"]
    else:
        A["consistent"] = None
        A["consistent_status"] = "not run (does not load)"
    if ext is not None:
        o = validate.oops_scan(work)
        A["oops"] = o
        A["oops_by_importance"] = o.get("by_importance") if o.get("status") == "ok" else None
    m["A_valid"] = A

    if not loadable:
        m["B_accurate"] = None
        m["C_traversable"] = None
        m["unloadable"] = True
        return m
    m["unloadable"] = False

    rows, crosswalk = read_csv(TDB_CSV), read_csv(CROSSWALK)
    tdb = Graph()
    tdb.parse(os.path.join(work, "tdb_data.ttl"), format="turtle")
    with open(os.path.join(work, "row_nodes.json"), encoding="utf-8") as f:
        row_nodes = json.load(f)
    with open(os.path.join(work, "load_report.json"), encoding="utf-8") as f:
        report = json.load(f)

    # ---- B. accurate ----
    B = {"recall": accuracy(rows, crosswalk, tdb, ext, row_nodes)}
    B["columns_unused"] = report.get("columns_unused")
    B["cells_failed_datatype"] = report.get("cells_failed_datatype")
    B["cells_not_in_map"] = report.get("cells_not_in_map")
    B["tdb_triples"] = report.get("triples")
    B["nodes_per_mapping_node"] = report.get("nodes_per_mapping_node")
    B["mis_assignment"] = mis_assignment(mapping, rows, ext, given)
    m["B_accurate"] = B

    # ---- C. traversable ----
    store = ox.Store()
    with gzip.open(base_nt, "rb") as f:
        store.bulk_load(input=f, format=ox.RdfFormat.N_TRIPLES, to_graph=ox.NamedNode(G_BASE))
    for path in validate.ONTOLOGIES:
        store.bulk_load(path=path, format=ox.RdfFormat.TURTLE, to_graph=ox.NamedNode(G_COSO))
    store.bulk_load(path=os.path.join(work, "extension.ttl"), format=ox.RdfFormat.TURTLE, to_graph=ox.NamedNode(G_EXT))
    store.bulk_load(path=os.path.join(work, "tdb_data.ttl"), format=ox.RdfFormat.TURTLE, to_graph=ox.NamedNode(G_TDB))
    m["store_quads"] = len(store)
    exp_base = base_expected(store)
    exp_tdb = tdb_expected(rows, crosswalk)
    cg = Combined(store)
    C = {"graph_nodes": cg.n, "graph_edges": int(len(cg.src)),
         "paths": path_metrics(cg, exp_tdb, exp_base, rows, row_nodes, instance_only=False),
         "paths_instance_only": path_metrics(cg, exp_tdb, exp_base, rows, row_nodes, instance_only=True)}
    data_nodes = {n for nodes in row_nodes.values() for n in nodes}
    with_label = sum(1 for n in data_nodes if cg.iri(n) in cg.has_label)
    C["labels"] = {
        "share_new_terms_with_label": A.get("share_new_terms_with_label"),
        "share_new_terms_with_comment": A.get("share_new_terms_with_comment"),
        "tdb_data_nodes": len(data_nodes), "tdb_data_nodes_with_label": with_label,
        "share_tdb_data_nodes_with_label": round(with_label / len(data_nodes), 4) if data_nodes else None,
    }
    C["join"] = join_metric(rows, crosswalk, tdb, row_nodes)
    m["C_traversable"] = C
    m["expected"] = {
        "S1_wells": len(exp_base["S1_wells"]), "S1_numeric_results_without_unit": exp_base["S1_numeric_results_without_unit"],
        "S1_results_in_other_units": exp_base["S1_results_in_other_units"],
        "cumberland_towns": len(exp_base["cumberland_towns"]),
        "gw_detected_substances": len(exp_base["gw_detected_substances"]),
        "T1": exp_tdb["T1"], "T2_value": str(exp_tdb["T2_value"]), "T2_refs": exp_tdb["T2_refs"],
        "T3": exp_tdb["T3"], "B1": exp_tdb["B1"],
    }
    if round_no == 2:
        exp2 = base_expected_r2(store, rows, crosswalk)
        exp2.update(tdb_expected_r2(rows))
        C["paths"].update(path_metrics_r2(cg, exp_tdb, exp2, rows, row_nodes, instance_only=False))
        C["paths_instance_only"].update(path_metrics_r2(cg, exp_tdb, exp2, rows, row_nodes, instance_only=True))
        m["expected"].update(expected_summary_r2(exp2))
    m["seconds"] = round(time.time() - t_start, 1)
    return m


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("builder")
    ap.add_argument("--build-dir", default=None, help="default: builds/<builder>")
    ap.add_argument("--out-dir", default=None, help="default: results/metrics (round 1), results/metrics_r2 (round 2)")
    ap.add_argument("--round", type=int, choices=(1, 2), default=1,
                    help="2 = twelve questions on base/maine_base_r2.nt.gz")
    ap.add_argument("--work-root", default=None, help="default: results/work (round 1), results/work_r2 (round 2)")
    args = ap.parse_args()
    args.out_dir = args.out_dir or os.path.join(RESULTS, "metrics" if args.round == 1 else "metrics_r2")
    build_dir = os.path.abspath(args.build_dir or os.path.join(BUILDS, args.builder))
    if args.builder.startswith("qwen"):
        # A model build is scored only once its run has a final status (passed or failed_after_5).
        run_path = os.path.join(build_dir, "run.json")
        status = None
        if os.path.exists(run_path):
            with open(run_path, encoding="utf-8") as f:
                status = json.load(f).get("final_status")
        if status is None:
            print(f"{args.builder}: run not finished (no final status in {run_path}); not evaluated")
            return
    metrics = evaluate(args.builder, build_dir, round_no=args.round, work_root=args.work_root)
    os.makedirs(args.out_dir, exist_ok=True)
    out = os.path.join(args.out_dir, args.builder + ".json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2, default=str)
    print(f"{args.builder}: wrote {out} (unloadable={metrics.get('unloadable')})")


if __name__ == "__main__":
    main()
