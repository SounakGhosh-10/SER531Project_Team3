"""
Pull a Maine extract of the four SAWGraph knowledge graphs on the Open
Knowledge Network (OKN), plus the ContaminOSO and FIO ontology files.
SER 531 class project.

The graphs are far too large to download whole (about 1.4 billion triples
together), so each table below is one SPARQL query against a public OKN
endpoint, limited to Maine. No account or API key is needed.

    sawgraph     SAWGraph PFAS KG       PFAS samples and observations (Maine EGAD + WQP)
    hydrologykg  SAWGraph Hydrology KG  public water systems, NHDPlus flow paths
    fiokg        SAWGraph FRS KG        EPA FRS facilities with NAICS industry codes
    spatialkg    SAWGraph Spatial KG    Maine state, counties and towns

Usage:
    python sawgraph_pull.py                 # pull everything (skips tables already saved)
    python sawgraph_pull.py --only facilities flowpaths
    python sawgraph_pull.py --force         # pull again even if the file exists
"""

import argparse
import collections
import csv
import gzip
import io
import os
import re
import sys
import time

import requests

ENDPOINT = "https://apps.okn.us/%s/sparql"

OUT_DIR = "sawgraph_dump"
ONTO_DIR = "ontologies"
TDB_DIR = "tdb_dump"

PAUSE = 1.0        # seconds between queries
MAX_TRIES = 4      # retries per query
TIMEOUT = 900      # seconds; samples, facilities and public water systems take 2-4 minutes each

# Maine is FIPS 23. Towns (county subdivisions) are Data Commons geoIds,
# counties are KnowWhereGraph administrative regions.
TOWN_PREFIX = "https://datacommons.org/browser/geoId/"
KWG_REGION = "http://stko-kwg.geog.ucsb.edu/lod/resource/administrativeRegion.USA."
ME_TOWN = TOWN_PREFIX + "23"
ME_COUNTY = KWG_REGION + "23"
COUNTY_IRI_LEN = len(KWG_REGION) + 5          # ...USA.23031
S2 = "s2.level13"

# NHDPlus HUC4 subregions that drain Maine (also cover small parts of NH and Canada)
MAINE_HUC4 = ["0101", "0102", "0103", "0104", "0105", "0106"]

PREFIXES = """
PREFIX coso: <http://w3id.org/coso/v1/contaminoso#>
PREFIX egad: <http://w3id.org/sawgraph/v1/me-egad#>
PREFIX wqp: <http://w3id.org/sawgraph/v1/us-wqp#>
PREFIX sdwisv: <http://w3id.org/sawgraph/v1/us-sdwis#>
PREFIX sdwis: <http://sawgraph.spatialai.org/v1/us-sdwis#>
PREFIX dsstox: <http://w3id.org/DSSTox/v1/>
PREFIX frs: <http://w3id.org/fio/v1/epa-frs#>
PREFIX fio: <http://w3id.org/fio/v1/fio#>
PREFIX nhd: <http://nhdplusv2.spatialai.org/v1/nhdplusv2#>
PREFIX hyf: <https://www.opengis.net/def/schema/hy_features/hyf/>
PREFIX kwg: <http://stko-kwg.geog.ucsb.edu/lod/ontology/>
PREFIX geo: <http://www.opengis.net/ont/geosparql#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX schema: <http://schema.org/>
"""

session = requests.Session()
session.headers["User-Agent"] = "SER531-class-project-sawgraph-pull (python-requests)"
session.headers["Accept"] = "text/csv"
# requests asks for gzip by default; the endpoint honours it, which makes the
# big queries roughly 15x faster than plain text.


# ---------------- queries ----------------
# Notes on the endpoint (QLever):
#  - GROUP_CONCAT silently drops IRIs and numbers, so wrap them in STR().
#  - BIND inside a nested OPTIONAL comes back empty; use FILTER instead.

def observation_query(which):
    """One row per observation. which = 'egad' (all of EGAD is Maine) or 'wqp' (Maine points only)."""
    if which == "egad":
        scope = "?observation a egad:EGAD-PFAS-Observation ."
    else:
        scope = """?observation a wqp:Observation ; coso:observedAtSamplePoint ?mepoint .
  ?mepoint kwg:sfWithin ?metown . FILTER(STRSTARTS(STR(?metown), "%s"))""" % ME_TOWN
    return PREFIXES + """
SELECT ?observation (SAMPLE(?s) AS ?sample) (SAMPLE(?sp) AS ?sample_point)
       (SAMPLE(?param) AS ?dataset_substance) (GROUP_CONCAT(DISTINCT STR(?dtx); separator="|") AS ?dtxsid)
       (SAMPLE(?t) AS ?time) (GROUP_CONCAT(DISTINCT STR(?v); separator="|") AS ?values)
       (SAMPLE(?u) AS ?unit) (GROUP_CONCAT(DISTINCT STR(?q); separator="|") AS ?lab_qualifier)
WHERE {
  %s
  ?observation coso:observedAtSamplePoint ?sp ; coso:analyzedSample ?s ; coso:hasResult ?r .
  OPTIONAL { ?observation coso:observedTime ?t }
  OPTIONAL { ?observation coso:ofDatasetSubstance ?param }
  OPTIONAL { ?observation coso:ofDSSToxSubstance ?dtx }
  OPTIONAL { ?r coso:measurementValue ?v }
  OPTIONAL { ?r coso:measurementUnit ?u }
  OPTIONAL { ?r coso:hasResultQualifier ?q .
             FILTER(CONTAINS(STR(?q), "oncentrationQualifier") || CONTAINS(STR(?q), "esultMeasureQualifier")) }
} GROUP BY ?observation
""" % scope


def sample_query(which):
    if which == "egad":
        scope = "?sample a egad:EGAD-Sample ."
    else:
        scope = """?o a wqp:Observation ; coso:analyzedSample ?sample ; coso:observedAtSamplePoint ?mepoint .
  ?mepoint kwg:sfWithin ?metown . FILTER(STRSTARTS(STR(?metown), "%s"))""" % ME_TOWN
    return PREFIXES + """
SELECT ?sample (SAMPLE(?id) AS ?identifier) (SAMPLE(?sp) AS ?sample_point) (SAMPLE(?f) AS ?sampled_feature)
       (GROUP_CONCAT(DISTINCT STR(?mt); separator="|") AS ?material_types)
       (GROUP_CONCAT(DISTINCT ?mtl; separator="|") AS ?material_type_labels)
       (GROUP_CONCAT(DISTINCT STR(?cls); separator="|") AS ?coso_sample_classes)
       (SAMPLE(?ft) AS ?feature_type)
WHERE {
  %s
  OPTIONAL { ?sample dcterms:identifier ?id }
  OPTIONAL { ?sample coso:fromSamplePoint ?sp }
  OPTIONAL { ?sample coso:isSampleOf ?f }
  OPTIONAL { ?sample coso:sampleOfMaterialType ?mt . OPTIONAL { ?mt rdfs:label ?mtl } }
  OPTIONAL { ?sample a ?cls . FILTER(STRSTARTS(STR(?cls), "http://w3id.org/coso/v1/contaminoso#")) }
  OPTIONAL { ?sample coso:sampleFeatureType ?ft }
} GROUP BY ?sample
""" % scope


def sample_point_query(which):
    if which == "egad":
        scope = "?sample_point a egad:EGAD-SamplePoint ."
    else:
        scope = """?o a wqp:Observation ; coso:observedAtSamplePoint ?sample_point .
  ?sample_point kwg:sfWithin ?metown . FILTER(STRSTARTS(STR(?metown), "%s"))""" % ME_TOWN
    return PREFIXES + """
SELECT ?sample_point (SAMPLE(?l) AS ?label) (SAMPLE(?ft) AS ?feature_type) (SAMPLE(?ftl) AS ?feature_type_label)
       (SAMPLE(?st) AS ?site) (SAMPLE(?tw) AS ?town) (SAMPLE(?cell) AS ?s2_cell) (SAMPLE(?w) AS ?wkt)
WHERE {
  %s
  OPTIONAL { ?sample_point rdfs:label ?l }
  OPTIONAL { ?sample_point coso:ofFeatureType ?ft . OPTIONAL { ?ft rdfs:label ?ftl } }
  OPTIONAL { ?sample_point egad:associatedSite ?st }
  OPTIONAL { ?sample_point kwg:sfWithin ?tw . FILTER(STRSTARTS(STR(?tw), "%s")) }
  OPTIONAL { ?sample_point kwg:sfWithin ?cell . FILTER(CONTAINS(STR(?cell), "%s")) }
  OPTIONAL { ?sample_point geo:hasGeometry/geo:asWKT ?w }
} GROUP BY ?sample_point
""" % (scope, TOWN_PREFIX, S2)


QUERIES = {}   # table name -> list of (graph, query); results are concatenated

QUERIES["observations"] = [("sawgraph", observation_query("egad")),
                           ("sawgraph", observation_query("wqp"))]
QUERIES["samples"] = [("sawgraph", sample_query("egad")),
                      ("sawgraph", sample_query("wqp"))]
QUERIES["sample_points"] = [("sawgraph", sample_point_query("egad")),
                            ("sawgraph", sample_point_query("wqp"))]

QUERIES["sites"] = [("sawgraph", PREFIXES + """
SELECT ?site (SAMPLE(?l) AS ?label) (SAMPLE(?num) AS ?site_number) (SAMPLE(?stype) AS ?site_type)
       (SAMPLE(?d) AS ?description) (GROUP_CONCAT(DISTINCT STR(?pws); separator="|") AS ?pwsid)
       (SAMPLE(?tw) AS ?town) (SAMPLE(?cell) AS ?s2_cell) (SAMPLE(?w) AS ?wkt)
WHERE {
  ?site a egad:EGAD-Site .
  OPTIONAL { ?site rdfs:label ?l }
  OPTIONAL { ?site egad:siteNumber ?num }
  OPTIONAL { ?site egad:siteType ?stype }
  OPTIONAL { ?site dcterms:description ?d }
  OPTIONAL { ?site sdwisv:hasPWSID ?pws }
  OPTIONAL { ?site kwg:sfWithin ?tw . FILTER(STRSTARTS(STR(?tw), "%s")) }
  OPTIONAL { ?site kwg:sfWithin ?cell . FILTER(CONTAINS(STR(?cell), "%s")) }
  OPTIONAL { ?site geo:hasGeometry/geo:asWKT ?w }
} GROUP BY ?site
""" % (TOWN_PREFIX, S2))]

QUERIES["substances"] = [("sawgraph", PREFIXES + """
SELECT ?dtxsid (SAMPLE(?l) AS ?label) (SAMPLE(?a) AS ?acronym)
       (GROUP_CONCAT(DISTINCT STR(?cas); separator="|") AS ?cas_numbers)
       (SAMPLE(?ccl) AS ?carbon_chain_length)
       (GROUP_CONCAT(DISTINCT STR(?cls); separator="|") AS ?pfas_classes)
WHERE {
  ?dtxsid a coso:Substance . FILTER(STRSTARTS(STR(?dtxsid), "http://w3id.org/DSSTox/v1/DTXSID"))
  OPTIONAL { ?dtxsid rdfs:label ?l }
  OPTIONAL { ?dtxsid skos:altLabel ?a }
  OPTIONAL { { ?dtxsid dsstox:hasCASRN ?cas } UNION { ?ds dsstox:sameAsDSSToxSubstance ?dtxsid ; coso:casNumber ?cas } }
  OPTIONAL { ?dtxsid dsstox:hasCarbonChainLength ?ccl }
  OPTIONAL { ?dtxsid a ?cls . FILTER(STRSTARTS(STR(?cls), "http://w3id.org/pfas/")) }
} GROUP BY ?dtxsid
""")]

QUERIES["dataset_substances"] = [("sawgraph", PREFIXES + """
SELECT ?dataset_substance (SAMPLE(?l) AS ?label) (GROUP_CONCAT(DISTINCT ?a; separator="|") AS ?acronyms)
       (GROUP_CONCAT(DISTINCT STR(?cas); separator="|") AS ?cas_numbers)
       (GROUP_CONCAT(DISTINCT STR(?dtx); separator="|") AS ?dtxsid)
WHERE {
  ?dataset_substance a coso:Substance . FILTER(!STRSTARTS(STR(?dataset_substance), "http://w3id.org/DSSTox/"))
  OPTIONAL { ?dataset_substance rdfs:label ?l }
  OPTIONAL { ?dataset_substance skos:altLabel ?a }
  OPTIONAL { ?dataset_substance coso:casNumber ?cas }
  OPTIONAL { ?dataset_substance dsstox:sameAsDSSToxSubstance ?dtx }
} GROUP BY ?dataset_substance
""")]

QUERIES["public_water_systems"] = [("hydrologykg", PREFIXES + """
SELECT ?pws (SAMPLE(?n) AS ?name) (GROUP_CONCAT(DISTINCT STR(?c); separator="|") AS ?counties)
       (SAMPLE(?pop) AS ?population_served) (SAMPLE(?conn) AS ?service_connections)
       (SAMPLE(?src) AS ?primary_source) (SAMPLE(?act) AS ?activity) (SAMPLE(?own) AS ?ownership)
       (GROUP_CONCAT(DISTINCT STR(?t); separator="|") AS ?pws_types)
       (SAMPLE(?fr) AS ?first_report) (SAMPLE(?lr) AS ?last_report) (SAMPLE(?de) AS ?deactivation_date)
WHERE {
  ?pws a sdwis:PublicWaterSystem .
  OPTIONAL { ?pws sdwis:pwsName ?n }
  OPTIONAL { ?pws kwg:spatialRelation ?c . FILTER(STRSTARTS(STR(?c), "%s")) }
  OPTIONAL { ?pws sdwis:populationServed ?pop }
  OPTIONAL { ?pws sdwis:serviceConnections ?conn }
  OPTIONAL { ?pws sdwis:primarySourceType ?src }
  OPTIONAL { ?pws sdwis:hasActivity ?act }
  OPTIONAL { ?pws sdwis:hasOwnership ?own }
  OPTIONAL { ?pws a ?t . FILTER(STRSTARTS(STR(?t), "http://sawgraph.spatialai.org/v1/us-sdwis#PublicWaterSystem-")) }
  OPTIONAL { ?pws sdwis:firstReport ?fr }
  OPTIONAL { ?pws sdwis:lastReport ?lr }
  OPTIONAL { ?pws sdwis:deactivationDate ?de }
} GROUP BY ?pws
""" % KWG_REGION)]

QUERIES["facilities"] = [("fiokg", PREFIXES + """
SELECT ?facility (SAMPLE(?id) AS ?frs_id) (SAMPLE(?l) AS ?name) (SAMPLE(?addr) AS ?address)
       (SAMPLE(?cty) AS ?county) (SAMPLE(?tw) AS ?town) (SAMPLE(?cell) AS ?s2_cell) (SAMPLE(?w) AS ?wkt)
       (GROUP_CONCAT(DISTINCT STR(?ind); separator="|") AS ?naics)
       (SAMPLE(?pf) AS ?epa_pfas_facility)
WHERE {
  ?facility a frs:FRS-Facility ; kwg:sfWithin ?cty .
  FILTER(STRSTARTS(STR(?cty), "%s") && STRLEN(STR(?cty)) = %d)
  OPTIONAL { ?facility frs:hasFRSId ?id }
  OPTIONAL { ?facility rdfs:label ?l }
  OPTIONAL { ?facility schema:address ?addr }
  OPTIONAL { ?facility kwg:sfWithin ?tw . FILTER(STRSTARTS(STR(?tw), "%s")) }
  OPTIONAL { ?facility kwg:sfWithin ?cell . FILTER(CONTAINS(STR(?cell), "%s")) }
  OPTIONAL { ?facility geo:hasGeometry/geo:asWKT ?w }
  OPTIONAL { ?facility fio:ofIndustry ?ind }
  OPTIONAL { ?facility a ?pf . FILTER(?pf = frs:EPA-PFAS-Facility) }
} GROUP BY ?facility
""" % (ME_COUNTY, COUNTY_IRI_LEN, TOWN_PREFIX, S2))]

QUERIES["naics"] = [("fiokg", PREFIXES + """
SELECT ?naics (SAMPLE(?c) AS ?code) (SAMPLE(?l) AS ?label)
       (GROUP_CONCAT(DISTINCT STR(?parent); separator="|") AS ?subcode_of)
       (GROUP_CONCAT(DISTINCT STR(?y); separator="|") AS ?years)
WHERE {
  ?naics a fio:Industry ; dcterms:identifier ?c .
  OPTIONAL { ?naics rdfs:label ?l }
  OPTIONAL { ?naics fio:subcodeOf ?parent }
  OPTIONAL { ?naics fio:ofYear ?y }
} GROUP BY ?naics
""")]

QUERIES["admin_regions"] = [("spatialkg", PREFIXES + """
SELECT ?region (SAMPLE(?l) AS ?label) (SAMPLE(?f) AS ?fips) (SAMPLE(?lt) AS ?level)
       (GROUP_CONCAT(DISTINCT STR(?p); separator="|") AS ?part_of)
WHERE {
  ?region kwg:hasFIPS ?f . FILTER(STRSTARTS(STR(?f), "23"))
  ?region a ?lt . FILTER(?lt IN (kwg:AdministrativeRegion_1, kwg:AdministrativeRegion_2, kwg:AdministrativeRegion_3))
  OPTIONAL { ?region rdfs:label ?l }
  OPTIONAL { ?region kwg:administrativePartOf ?p }
} GROUP BY ?region
""")]

HUC_FILTER = " || ".join('STRSTARTS(STR(?rc), "%s")' % h for h in MAINE_HUC4)

QUERIES["flowpaths"] = [("hydrologykg", PREFIXES + """
SELECT ?flowpath (SAMPLE(?cid) AS ?comid) (SAMPLE(?n) AS ?name) (SAMPLE(?rc) AS ?reach_code)
       (SAMPLE(?ft) AS ?ftype) (SAMPLE(?fc) AS ?fcode)
       (GROUP_CONCAT(DISTINCT STR(?down); separator="|") AS ?downstream)
WHERE {
  ?flowpath a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(%s)
  OPTIONAL { ?flowpath nhd:hasCOMID ?cid }
  OPTIONAL { ?flowpath rdfs:label ?n }
  OPTIONAL { ?flowpath nhd:hasFTYPE ?ft }
  OPTIONAL { ?flowpath nhd:hasFCODE ?fc }
  OPTIONAL { ?flowpath hyf:downstreamFlowPath ?down . FILTER(?down != ?flowpath) }
} GROUP BY ?flowpath
""" % HUC_FILTER)]

QUERIES["flowpath_s2"] = [("hydrologykg", PREFIXES + """
SELECT ?flowpath ?s2_cell
WHERE {
  ?flowpath a hyf:HY_FlowPath ; nhd:hasReachCode ?rc . FILTER(%s)
  ?flowpath kwg:sfCrosses ?s2_cell .
}
""" % HUC_FILTER)]

# big tables are written gzipped to keep the repository small
GZIP_TABLES = {"observations", "samples", "flowpath_s2"}

# Ontology files the project extends (ContaminOSO, FIO) plus the modules the
# SAWGraph data actually uses. Raw GitHub URLs from github.com/SAWGraph.
GH = "https://raw.githubusercontent.com/SAWGraph/%s/main/%s"
ONTOLOGIES = [
    ("contaminoso", "v1/contaminoso_core.ttl"),
    ("contaminoso", "v1/contaminoso_full.ttl"),
    ("contaminoso", "v1/contaminoso_materialSample_ext.ttl"),
    ("contaminoso", "v1/contaminoso_dsstox_ext.ttl"),
    ("contaminoso", "v1/contaminoso_stad_qudt.ttl"),
    ("contaminoso", "implementation/extension/pfas.ttl"),
    ("contaminoso", "implementation/shacl/coso_shacl.ttl"),
    ("contaminoso", "competencyQuestions/readme.md"),
    ("fio", "ontology/fio.ttl"),
    ("fio", "datasets/federal/naics/naics_base.ttl"),
    ("fio", "datasets/federal/us-frs/ontology/epa-frs.ttl"),
]


# ---------------- requests ----------------

def sparql(graph, query):
    """POST a query and return the CSV result as a list of dicts."""
    wait = 5
    for attempt in range(1, MAX_TRIES + 1):
        time.sleep(PAUSE)
        try:
            r = session.post(ENDPOINT % graph, data={"query": query}, timeout=TIMEOUT)
            if r.status_code != 200:
                raise Exception("HTTP %d: %s" % (r.status_code, r.text[:300]))
            # errors come back as JSON with status 200 on some versions
            if r.text.lstrip().startswith("{") and '"exception"' in r.text[:2000]:
                raise Exception("query error: %s" % r.text[:500])
            r.encoding = "utf-8"
            return list(csv.DictReader(io.StringIO(r.text)))
        except Exception as e:
            print("    try %d failed on %s: %s" % (attempt, graph, e))
            if attempt == MAX_TRIES:
                raise
            time.sleep(wait)
            wait *= 2


def table_path(name):
    ext = ".csv.gz" if name in GZIP_TABLES else ".csv"
    return os.path.join(OUT_DIR, name + ext)


def open_in(path):
    if path.endswith(".gz"):
        return io.TextIOWrapper(gzip.open(path, "rb"), encoding="utf-8", newline="")
    return open(path, encoding="utf-8", newline="")


def write_csv(path, rows, fields):
    """Write to a temp file first; gzip when the final name ends in .gz."""
    tmp = path + ".tmp"
    with open(tmp, "wb") as raw:
        stream = raw
        if path.endswith(".gz"):
            # fixed name and mtime=0 so re-running on the same data gives identical bytes
            stream = gzip.GzipFile(filename=os.path.basename(path)[:-3], mode="wb", fileobj=raw, mtime=0)
        with io.TextIOWrapper(stream, encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
    os.replace(tmp, path)


def read_csv(path):
    with open_in(path) as f:
        return list(csv.DictReader(f))


# ---------------- clean-up of query results ----------------

NUMBER = re.compile(r"^-?\d+(\.\d+)?([eE][-+]?\d+)?$")


def split_value(values):
    """'202' -> ('202', 'detect'); 'non-detect|non-quantified' -> ('', 'non-detect')."""
    parts = [p for p in values.split("|") if p]
    nums = [p for p in parts if NUMBER.match(p)]
    words = [p for p in parts if not NUMBER.match(p)]
    if len(nums) == 1 and not words:
        return nums[0], "detect"
    if not nums and words:
        return "", "non-detect" if "non-detect" in words else words[0]
    if not parts:
        return "", ""
    # a few observation IRIs carry two results in the source data
    return "", "ambiguous"


# ---------------- pulling ----------------

def pull_table(name, force=False):
    path = table_path(name)
    if os.path.exists(path) and not force:
        print("%-22s already saved, skipping" % name)
        return
    rows, fields = [], None
    for graph, query in QUERIES[name]:
        t0 = time.time()
        part = sparql(graph, query)
        print("%-22s %-12s %8d rows  %5.0fs" % (name, graph, len(part), time.time() - t0))
        if part and fields is None:
            fields = list(part[0].keys())
        rows.extend(part)
    if name == "observations":
        for r in rows:
            r["source"] = "egad" if "me-egad" in r["observation"] else "wqp"
            r["value"], r["result"] = split_value(r["values"])
        fields = ["observation", "source", "sample", "sample_point", "dataset_substance", "dtxsid",
                  "time", "value", "result", "unit", "lab_qualifier", "values"]
    elif name in ("samples", "sample_points"):
        key = fields[0]
        for r in rows:
            r["source"] = "egad" if "me-egad" in r[key] else "wqp"
        fields = fields + ["source"]
    write_csv(path, rows, fields or [])


def pull_ontologies(force=False):
    os.makedirs(ONTO_DIR, exist_ok=True)
    for repo, path in ONTOLOGIES:
        local = os.path.join(ONTO_DIR, repo + "__" + path.replace("/", "__"))
        if os.path.exists(local) and not force:
            continue
        time.sleep(PAUSE)
        r = session.get(GH % (repo, path), headers={"Accept": "*/*"}, timeout=120)
        r.raise_for_status()
        with open(local, "wb") as f:
            f.write(r.content)
        print("ontology  %-60s %7d bytes" % (repo + "/" + path, len(r.content)))


# ---------------- TDB <-> SAWGraph substance crosswalk ----------------

# Same substance, different identifier: the TDB lists the salt or an isomer
# CAS, or SAWGraph has no CAS / acronym for the DTXSID. Checked by name
# against EPA CompTox (Nov 2026). Review before relying on these.
MANUAL_CROSSWALK = {
    "DTXSID70880215": "GenX",          # HFPO-DA acid; TDB lists the ammonium salt CAS 62037-80-3
    "DTXSID40881350": "ADONA",         # 4,8-dioxa-3H-perfluorononanoic acid
    "DTXSID10624392": "N-MeFOSAA",     # TDB lists isomer CAS 909405-48-7
    "DTXSID80892506": "6:2 Cl-PFESA",  # 9Cl-PF3ONS, main component of F-53B
    "DTXSID101348698": "6:2 Cl-PFESA", # anion of the above
    "DTXSID40892507": "8:2 Cl-PFESA",  # 11Cl-PF3OUdS
    "DTXSID3059921": "PFTetA",         # PFTeDA; the TDB CAS line was not parsed
}

ANION_ENDINGS = [("sulfonate", "sulfonic acid"), ("carboxylate", "carboxylic acid"), ("oate", "oic acid")]


def build_crosswalk():
    """Map every DTXSID observed in Maine to a TDB PFAS form, with the method used."""
    need = [table_path("substances"), table_path("observations"),
            os.path.join(TDB_DIR, "pfas_compounds.csv"), os.path.join(TDB_DIR, "removal_data.csv")]
    if not all(os.path.exists(p) for p in need):
        print("crosswalk: missing input, skipping")
        return
    digits = lambda s: re.sub(r"\D", "", s or "")
    key = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())

    tdb = read_csv(os.path.join(TDB_DIR, "pfas_compounds.csv"))
    tdb_rows = collections.Counter(r["form_of_contaminant"] for r in read_csv(os.path.join(TDB_DIR, "removal_data.csv"))
                                   if r["contid"] == "11020")
    by_cas = {digits(t["cas"]): t["acronym"] for t in tdb if t["cas"] and t["acronym"]}
    by_acr = {key(f): f for f in tdb_rows if f}
    by_acr.update({key(t["acronym"]): t["acronym"] for t in tdb if t["acronym"]})
    tdb_cas = {t["acronym"]: t["cas"] for t in tdb if t["acronym"]}

    subs = {r["dtxsid"].rsplit("/", 1)[1]: r for r in read_csv(table_path("substances"))}
    acid_by_label = {key(r["label"]): d for d, r in subs.items() if r["label"]}

    counts = collections.defaultdict(lambda: [0, 0])
    for r in read_csv(table_path("observations")):
        for d in filter(None, r["dtxsid"].split("|")):
            d = d.rsplit("/", 1)[1]
            counts[d][0] += 1
            counts[d][1] += r["result"] == "detect"

    def match(d, depth=0):
        s = subs.get(d, {})
        by_acronym = by_acr.get(key(s.get("acronym")), "")
        for c in (s.get("cas_numbers") or "").split("|"):
            if digits(c) in by_cas:
                form = by_cas[digits(c)]
                # The TDB overview text gives PFPeS's CAS to a "PFHeS" with no data rows,
                # while the rows themselves say PFPeS (see README). Prefer the acronym then.
                if not tdb_rows.get(form) and tdb_rows.get(by_acronym):
                    return by_acronym, "acronym (CAS points to TDB '%s', which has no rows)" % form
                return form, "cas"
        if by_acronym:
            return by_acronym, "acronym"
        if d in MANUAL_CROSSWALK:
            return MANUAL_CROSSWALK[d], "manual"
        label = (s.get("label") or "").strip()
        for end, acid in ANION_ENDINGS:
            if depth == 0 and label.lower().endswith(end):
                other = acid_by_label.get(key(label[: -len(end)] + acid))
                if other and other != d:
                    form, how = match(other, 1)
                    if form:
                        return form, "anion of %s (%s)" % (other, how)
        return "", ""

    rows = []
    for d, (n, det) in sorted(counts.items(), key=lambda x: -x[1][1]):
        s = subs.get(d, {})
        form, how = match(d)
        rows.append({"dtxsid": d, "label": s.get("label", ""), "acronym": s.get("acronym", ""),
                     "sawgraph_cas": s.get("cas_numbers", ""), "maine_observations": n, "maine_detects": det,
                     "tdb_form": form, "tdb_cas": tdb_cas.get(form, ""), "tdb_rows": tdb_rows.get(form, 0) if form else 0,
                     "match_method": how})
    path = os.path.join(OUT_DIR, "tdb_substance_crosswalk.csv")
    write_csv(path, rows, list(rows[0].keys()))
    # share of Maine detections whose substance reaches at least one TDB removal row
    det = [r for r in rows if r["maine_detects"]]
    total = sum(r["maine_detects"] for r in det) or 1
    cas = sum(r["maine_detects"] for r in det if r["match_method"] == "cas" and r["tdb_rows"])
    full = sum(r["maine_detects"] for r in det if r["tdb_rows"])
    print("crosswalk: %d substances detected in Maine (%d detections). Reaching TDB removal data: "
          "CAS-only join %.1f%%, full crosswalk %.1f%% (%d of %d substances)"
          % (len(det), total, 100.0 * cas / total, 100.0 * full / total,
             sum(1 for r in det if r["tdb_rows"]), len(det)))


# ---------------- main ----------------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="+", choices=list(QUERIES) + ["ontologies", "crosswalk"])
    ap.add_argument("--force", action="store_true", help="pull again even if a file exists")
    args = ap.parse_args()
    os.makedirs(OUT_DIR, exist_ok=True)

    todo = args.only or list(QUERIES) + ["ontologies", "crosswalk"]
    failed = []
    for name in todo:
        try:
            if name == "ontologies":
                pull_ontologies(args.force)
            elif name == "crosswalk":
                build_crosswalk()
            else:
                pull_table(name, args.force)
        except Exception as e:
            print("FAILED %s: %s" % (name, e))
            failed.append(name)
    if failed:
        print("failed:", ", ".join(failed))
        sys.exit(1)


if __name__ == "__main__":
    main()
