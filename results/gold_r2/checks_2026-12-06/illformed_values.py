"""How many measured values in the base graph are ill-formed numeric literals (isNumeric is false
although the text is a number), and which questions could they touch?

    python illformed_values.py <folder of the query store that slm/run_queries.py built for the human graph>
"""
import sys
from collections import Counter

import pyoxigraph as ox

s = ox.Store.read_only(sys.argv[1])
P = """PREFIX coso: <http://w3id.org/coso/v1/contaminoso#>
PREFIX me_egad: <http://w3id.org/sawgraph/v1/me-egad#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
"""
q = lambda text: list(s.query(P + text, use_default_graph_as_union=True))

r = q("SELECT (COUNT(*) AS ?n) WHERE { ?res coso:measurementValue ?v }")[0]
print("measurementValue triples:", r[0].value)
r = q("SELECT (COUNT(*) AS ?n) WHERE { ?res coso:measurementValue ?v . FILTER(isNumeric(?v)) }")[0]
print("  isNumeric:", r[0].value)
rows = q("SELECT ?v WHERE { ?res coso:measurementValue ?v . FILTER(!isNumeric(?v)) }")
kinds = Counter()
bad = []
for (v,) in rows:
    dt = v.datatype.value.rsplit("#", 1)[-1] if isinstance(v, ox.Literal) else "iri"
    try:
        float(v.value)
        looks = "number-like"
        bad.append(v)
    except ValueError:
        looks = "text"
    kinds[(dt, looks)] += 1
print("  not isNumeric:", len(rows), dict(kinds))
print("  examples of number-like values that fail isNumeric:", sorted({b.value for b in bad})[:8])

# where are they: substance, feature type of the sample point, material type of the sample
rows = q("""SELECT ?sub ?ft ?mt ?point ?v WHERE {
  ?res coso:measurementValue ?v . FILTER(!isNumeric(?v) && DATATYPE(?v) = xsd:decimal)
  ?obs coso:hasResult ?res .
  OPTIONAL { ?obs coso:ofDSSToxSubstance ?sub }
  OPTIONAL { ?obs coso:observedAtSamplePoint ?point . OPTIONAL { ?point coso:ofFeatureType ?ft } }
  OPTIONAL { ?obs coso:analyzedSample ?sm . ?sm coso:sampleOfMaterialType ?mt }
}""")
print("observations behind them (one line per observation and material type):", len(rows))
short = lambda t: "-" if t is None else t.value.rsplit("/", 1)[-1].rsplit("#", 1)[-1].rsplit(".", 1)[-1]
print("  by feature type:", Counter(short(r[1]) for r in rows))
print("  by material type:", Counter(short(r[2]) for r in rows))
print("  by substance:", Counter(short(r[0]) for r in rows).most_common(30))
print("  sample points:", Counter(short(r[3]) for r in rows))
