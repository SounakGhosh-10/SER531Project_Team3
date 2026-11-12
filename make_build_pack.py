"""
Build the generated files in build_pack/ and loader/ from tdb_dump/ and sawgraph_dump/.

    python make_build_pack.py              # everything
    python make_build_pack.py --no-network # skip re-fetching build_pack/sawgraph_example.ttl

Writes:
  loader/tdb_pfas.csv              all PFAS rows of the TDB, the columns builders map (the loader's input)
  build_pack/tdb_sample_rows.csv   20 of those rows, chosen deterministically to cover the value range
  build_pack/substance_crosswalk.csv  TDB compound name -> CAS -> SAWGraph DTXSID IRIs
  build_pack/sawgraph_example.ttl  real SAWGraph triples for one PFOS observation (needs rdflib + network)
"""
import argparse
import csv
import os
import random

import requests

TDB_DIR = "tdb_dump"
SAW_DIR = "sawgraph_dump"
PACK_DIR = "build_pack"
LOADER_DIR = "loader"
PFAS_CONTID = "11020"
SEED = 531
N_SAMPLE = 20

COLUMNS = ["row_id", "treatmentProcess", "form_of_contaminant", "removal_raw", "removal_qualifier",
           "removal_value", "removal_type", "scale", "water", "reference_number", "author", "year"]

# Spelling variants of the same removal type in the TDB.
REMOVAL_TYPE_FIX = {"Percent": "Percent Removal", "percent": "Percent Removal"}

DSSTOX = "http://w3id.org/DSSTox/v1/"
EXAMPLE_OBS = ("http://w3id.org/sawgraph/v2/me-egad-data#d.egad.observation."
               "102942.L205648502.AAWHAAWH-WG1450158.20201216.1763231")
COSO = "http://w3id.org/coso/v1/contaminoso#"


def write_csv(path, rows, fields):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"  {path}: {len(rows)} rows")


def tdb_rows():
    rows = []
    with open(os.path.join(TDB_DIR, "removal_data.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["contid"] != PFAS_CONTID:
                continue
            r["removal_type"] = REMOVAL_TYPE_FIX.get(r["removal_type"], r["removal_type"])
            r["row_id"] = f"r{len(rows) + 1:04d}"
            rows.append(r)
    return rows


def pick_sample(rows):
    """Cover the values the questions touch, then fill to N_SAMPLE with a seeded draw."""
    rng = random.Random(SEED)
    wanted = [
        lambda r: r["form_of_contaminant"] == "PFOS" and r["scale"] == "Full",
        lambda r: r["form_of_contaminant"] == "PFOA" and r["treatmentProcess"] == "Ion Exchange",
        lambda r: r["treatmentProcess"] == "Granular Activated Carbon" and r["water"] == "Ground Water",
        lambda r: r["treatmentProcess"] == "Membrane Separation",
        lambda r: r["scale"] == "Bench" and r["water"] == "Lab Water",
        lambda r: r["scale"] == "Pilot" and r["water"] == "Surface Water",
        lambda r: r["removal_qualifier"] == ">",
        lambda r: r["removal_qualifier"] == "<",
        lambda r: r["removal_raw"] and not r["removal_value"],          # range such as "89 to 99#"
        lambda r: not r["removal_raw"],                                  # blank removal
        lambda r: r["scale"] == "",
        lambda r: r["form_of_contaminant"] == "GenX",
        lambda r: r["form_of_contaminant"] == "PFOS (branched)",
        lambda r: r["form_of_contaminant"] == "FtS 6:2",
        lambda r: r["treatmentProcess"] == "Conventional Treatment",
    ]
    chosen = []
    for test in wanted:
        pool = [r for r in rows if test(r) and r not in chosen]
        if pool:
            chosen.append(rng.choice(pool))
    rest = [r for r in rows if r not in chosen]
    chosen += rng.sample(rest, N_SAMPLE - len(chosen))
    return sorted(chosen, key=lambda r: r["row_id"])


def crosswalk(rows):
    forms = sorted({r["form_of_contaminant"] for r in rows if r["form_of_contaminant"]})
    names = {}
    with open(os.path.join(TDB_DIR, "pfas_compounds.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["acronym"]:
                names[r["acronym"]] = r
    links = {}
    with open(os.path.join(SAW_DIR, "tdb_substance_crosswalk.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["tdb_form"]:
                links.setdefault(r["tdb_form"], []).append(r)
    out = []
    for form in forms:
        hits = links.get(form, [])
        out.append({
            "tdb_form": form,
            "name": names.get(form, {}).get("name", ""),
            "cas": names.get(form, {}).get("cas", ""),
            "sawgraph_substances": " ".join(DSSTOX + h["dtxsid"] for h in hits),
            "sawgraph_labels": " | ".join(h["label"] for h in hits if h["label"]),
        })
    return out


def example_ttl(path):
    """Real triples for one observation and the nodes it points to, as served by OKN."""
    from rdflib import BNode, Graph, Namespace, URIRef
    from rdflib.namespace import OWL, RDF, RDFS

    def describe(iri):
        q = "CONSTRUCT { <%s> ?p ?o } WHERE { <%s> ?p ?o }" % (iri, iri)
        r = requests.post("https://apps.okn.us/sawgraph/sparql", data={"query": q},
                          headers={"Accept": "text/turtle"}, timeout=120)
        r.raise_for_status()
        g = Graph()
        g.parse(data=r.text, format="turtle")
        return g

    g = describe(EXAMPLE_OBS)
    obs = URIRef(EXAMPLE_OBS)
    for prop in ["hasResult", "analyzedSample", "observedAtSamplePoint", "ofDSSToxSubstance"]:
        for o in list(g.objects(obs, URIRef(COSO + prop))):
            g += describe(str(o))
    # drop self sameAs links and owl:Thing types: present in the endpoint but noise for a reader
    for s, p, o in list(g):
        if (p == OWL.sameAs and s == o) or (p == RDF.type and (o == OWL.Thing or isinstance(o, BNode))) \
                or p in (RDFS.isDefinedBy, RDFS.seeAlso):
            g.remove((s, p, o))
    for prefix, ns in [("coso", COSO), ("sosa", "http://www.w3.org/ns/sosa/"),
                       ("qudt", "http://qudt.org/schema/qudt/"), ("unit", "http://qudt.org/vocab/unit/"),
                       ("dsstox", DSSTOX), ("kwg-ont", "http://stko-kwg.geog.ucsb.edu/lod/ontology/"),
                       ("me_egad", "http://w3id.org/sawgraph/v1/me-egad#"),
                       ("me_egad_data", "http://w3id.org/sawgraph/v2/me-egad-data#"),
                       ("prov", "http://www.w3.org/ns/prov#"), ("geo", "http://www.opengis.net/ont/geosparql#"),
                       ("edam", "http://edamontology.org/"), ("stad", "http://purl.org/spatialai/stad/v2/core/"),
                       ("spatial", "http://purl.org/spatialai/spatial/spatial-full#")]:
        g.bind(prefix, Namespace(ns))
    header = ("# Real SAWGraph triples (https://apps.okn.us/sawgraph/sparql) for one PFOS observation\n"
              "# at a private well in Maine, plus its result, sample, sample point and substance.\n"
              "# The endpoint also stores inferred super-property triples; they are kept here as served,\n"
              "# except owl:sameAs self-links, owl:Thing types, rdfs:isDefinedBy and rdfs:seeAlso.\n\n")
    with open(path, "w", encoding="utf-8") as f:
        f.write(header + g.serialize(format="turtle"))
    print(f"  {path}: {len(g)} triples")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-network", action="store_true")
    args = ap.parse_args()
    os.makedirs(PACK_DIR, exist_ok=True)
    os.makedirs(LOADER_DIR, exist_ok=True)
    rows = tdb_rows()
    write_csv(os.path.join(LOADER_DIR, "tdb_pfas.csv"), rows, COLUMNS)
    write_csv(os.path.join(PACK_DIR, "tdb_sample_rows.csv"), pick_sample(rows), COLUMNS)
    write_csv(os.path.join(PACK_DIR, "substance_crosswalk.csv"), crosswalk(rows),
              ["tdb_form", "name", "cas", "sawgraph_substances", "sawgraph_labels"])
    if not args.no_network:
        example_ttl(os.path.join(PACK_DIR, "sawgraph_example.ttl"))


if __name__ == "__main__":
    main()
