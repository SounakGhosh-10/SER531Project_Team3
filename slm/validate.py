"""
Mechanical validation of one build folder. Used by the build loop (run_build.py) and by the
evaluation (evaluate.py), so every builder, human or model, goes through the same checks.

    python slm/validate.py builds/<builder>            # all stages, prints a JSON summary

Stages, in order:
  1. loader check     python loader/load_tdb.py <dir> --check        (its ERROR lines, unchanged)
  2. load             python loader/load_tdb.py <dir>                (writes tdb_data.ttl, ...)
  3. reason           HermiT (the one bundled with owlready2) on extension.ttl + the three
                      ContaminOSO files + tdb_data.ttl
  4. OOPS!            critical pitfalls, only when OOPS! is part of the loop (see config.json)

The settings that must be the same for every build live in slm/config.json.
"""
import json
import os
import random
import re
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LOADER = os.path.join(ROOT, "loader", "load_tdb.py")
ONTOLOGIES = [os.path.join(ROOT, "ontologies", f) for f in (
    "contaminoso__v1__contaminoso_core.ttl",
    "contaminoso__v1__contaminoso_dsstox_ext.ttl",
    "contaminoso__v1__contaminoso_materialSample_ext.ttl",
)]
OWL_IMPORTS = "http://www.w3.org/2002/07/owl#imports"

with open(os.path.join(HERE, "config.json"), encoding="utf-8") as _f:
    CONFIG = json.load(_f)

MISSING_BLOCKS = "Your answer must contain a turtle block and a json block."


# ---------------- loader ----------------

def run_loader(build_dir, check_only):
    """Run the shared loader. Returns (exit code, error lines unchanged, warning lines, stdout)."""
    cmd = [sys.executable, LOADER, build_dir] + (["--check"] if check_only else [])
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=ROOT)
    errors, warnings, cur = [], [], None
    for line in p.stdout.split("\n"):
        if line.startswith("ERROR "):
            cur = [line]
            errors.append(cur)
        elif line.startswith("WARNING "):
            cur = [line]
            warnings.append(cur)
        elif re.match(r"^\d+ error\(s\); nothing loaded\.$", line) or line.startswith("Mapping and extension are valid.") \
                or line.startswith("Loaded "):
            cur = None
        elif cur is not None:
            cur.append(line)      # continuation of a multi-line message (rdflib parse errors)
    join = lambda parts: "\n".join(parts).rstrip("\n")
    errors = [join(e) for e in errors]
    if p.returncode != 0 and not errors:
        # the loader itself crashed: report its last stderr line so the failure is visible
        tail = (p.stderr.strip().split("\n") or [""])[-1]
        errors = [f"ERROR loader crashed: {tail}"]
    return p.returncode, errors, [join(w) for w in warnings], p.stdout


# ---------------- reasoning ----------------

def sample_row_ids(n_rows=3783):
    """The fixed row sample shared by reasoning (if sampled) and by the accuracy metric."""
    ids = [f"r{i:04d}" for i in range(1, n_rows + 1)]
    return sorted(random.Random(CONFIG["sample_seed"]).sample(ids, CONFIG["sample_rows"]))


def merged_ntriples(build_dir, out_path, data_mode):
    """extension.ttl + ContaminOSO + TDB data -> one N-Triples file, owl:imports removed.

    data_mode: 'full' (all of tdb_data.ttl), 'sample' (only triples whose subject is a node of the
    fixed 200-row sample, from row_nodes.json) or 'none' (ontology only).
    """
    from rdflib import Graph, URIRef
    g = Graph()
    for path in ONTOLOGIES:
        g.parse(path, format="turtle")
    g.parse(os.path.join(build_dir, "extension.ttl"), format="turtle")
    n_data = 0
    if data_mode != "none":
        data = Graph()
        data.parse(os.path.join(build_dir, "tdb_data.ttl"), format="turtle")
        if data_mode == "sample":
            with open(os.path.join(build_dir, "row_nodes.json"), encoding="utf-8") as f:
                row_nodes = json.load(f)
            keep = {URIRef(n) for rid in sample_row_ids(len(row_nodes)) for n in row_nodes.get(rid, [])}
            for t in data:
                if t[0] in keep:
                    g.add(t)
                    n_data += 1
        else:
            n_data = len(data)
            g += data
    # The three ContaminOSO files are given locally; never let a reasoner fetch imports from the web.
    g.remove((None, URIRef(OWL_IMPORTS), None))
    g.serialize(out_path, format="nt", encoding="utf-8")
    return len(g), n_data


_CHILD = r"""
import json, sys
import owlready2
from owlready2 import World, sync_reasoner_hermit, OwlReadyInconsistentOntologyError
owlready2.reasoning.JAVA_MEMORY = int(sys.argv[2])
out = {"status": "error", "message": ""}
try:
    world = World()
    world.get_ontology("file://" + sys.argv[1]).load(format="ntriples")
    with world.get_ontology("http://w3id.org/sawgraph-tdb/inferences#"):
        sync_reasoner_hermit(world, debug=0, ignore_unsupported_datatypes=(sys.argv[3] == "1"))
    out = {"status": "consistent", "message": ""}
    try:
        out["unsatisfiable_classes"] = sorted(c.iri for c in world.inconsistent_classes())
    except Exception as e:
        out["unsatisfiable_classes_error"] = str(e)[:300]
except OwlReadyInconsistentOntologyError as e:
    out = {"status": "inconsistent", "message": str(e)}
except Exception as e:
    out = {"status": "error", "message": type(e).__name__ + ": " + str(e)}
print("\n@@RESULT@@" + json.dumps(out))
"""


def _run_group(cmd, timeout, env=None):
    """Run a command in its own process group so a timeout also kills the Java child."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         start_new_session=True, env=env)
    try:
        out, _ = p.communicate(timeout=timeout)
        return p.returncode, out, False
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, _ = p.communicate()
        return -9, out, True


def java_error_summary(text):
    """First exception line of a Java stack trace, on one line."""
    lines = [ln.strip() for ln in text.replace("\r", "").split("\n") if ln.strip()]
    lines = [ln for ln in lines if not ln.startswith("OwlReadyJavaError: Java error message is:")
             and ln != "Java error message is:"]
    for i, ln in enumerate(lines):
        if re.search(r"(Exception|Error)\b", ln) and not ln.startswith("at "):
            msg = [ln]
            for nxt in lines[i + 1:]:          # HermiT wraps its message over several lines
                if nxt.startswith("at ") or nxt.startswith("Caused by"):
                    break
                msg.append(nxt)
            return " ".join(msg)[:800]
    return (lines[-1] if lines else "")[:600]


def pellet_explain(nt_path, timeout):
    """Justification for an inconsistency, from the Pellet bundled with owlready2 (`pellet explain`)."""
    import owlready2
    from owlready2 import reasoning
    cmd = [owlready2.JAVA_EXE, "-Xmx%sM" % CONFIG["java_memory_mb"], "-cp", reasoning._PELLET_CLASSPATH,
           "pellet.Pellet", "explain", "--ignore-imports", nt_path]
    code, out, timed_out = _run_group(cmd, timeout)
    if timed_out:
        return ""
    lines = [ln.strip() for ln in out.replace("\r", "").split("\n") if ln.strip()]
    lines = [ln for ln in lines if not re.match(r"^(SLF4J|WARNING|log4j|There are \d+ input)", ln)]
    return " ".join(lines)[:3000]


def reason(build_dir, data_mode=None, work_dir=None):
    """HermiT consistency check. Returns a dict with status consistent / inconsistent / error / timeout."""
    data_mode = data_mode or CONFIG["reasoning_data"]
    work_dir = work_dir or build_dir
    nt_path = os.path.join(work_dir, f"reasoner_input_{data_mode}.nt")
    t0 = time.time()
    try:
        n_triples, n_data = merged_ntriples(build_dir, nt_path, data_mode)
    except Exception as e:
        return {"status": "error", "message": f"could not assemble reasoner input: {type(e).__name__}: {e}",
                "data_mode": data_mode, "seconds": round(time.time() - t0, 1)}
    cmd = [sys.executable, "-c", _CHILD, nt_path, str(CONFIG["java_memory_mb"]),
           "1" if CONFIG["hermit_ignore_unsupported_datatypes"] else "0"]
    code, out, timed_out = _run_group(cmd, CONFIG["reasoner_timeout_s"])
    res = {"data_mode": data_mode, "input_triples": n_triples, "data_triples": n_data,
           "reasoner": "HermiT (owlready2 %s)" % _owlready_version()}
    if timed_out:
        res.update(status="timeout", message=f"HermiT did not finish within {CONFIG['reasoner_timeout_s']} s")
    else:
        m = re.search(r"@@RESULT@@(.*)", out)
        if not m:
            res.update(status="error", message="reasoner process ended without a result: " + java_error_summary(out))
        else:
            res.update(json.loads(m.group(1)))
            if res["status"] == "error":
                res["java_error"] = java_error_summary(res["message"])
    res["seconds"] = round(time.time() - t0, 1)
    if res["status"] == "inconsistent":
        t1 = time.time()
        res["explanation"] = pellet_explain(nt_path, CONFIG["explain_timeout_s"])
        res["explain_seconds"] = round(time.time() - t1, 1)
    return res


def _owlready_version():
    try:
        import owlready2
        return owlready2.VERSION
    except Exception:
        return "?"


def reason_error_line(res):
    """The single feedback line for a failed reasoning stage, or None when nothing is fed back."""
    if res["status"] == "inconsistent":
        expl = re.sub(r"\s+", " ", res.get("explanation") or "").strip()
        base = "ERROR extension.ttl: the ontology with the loaded TDB data is inconsistent (HermiT reasoner)."
        return base + (f" Explanation: {expl}" if expl else " The reasoner gave no further explanation.")
    if res["status"] == "error":
        msg = re.sub(r"\s+", " ", res.get("java_error") or res.get("message") or "").strip()
        return f"ERROR extension.ttl: the HermiT reasoner could not process the ontology with the loaded TDB data: {msg}"
    return None   # consistent, or timeout (not attributable to the build; recorded only)


# ---------------- OOPS! ----------------

OOPS_URL = "https://oops.linkeddata.es/rest"


def oops_scan(build_dir, timeout=120, tries=3):
    """Send extension.ttl (as RDF/XML) to the OOPS! REST service. Returns its pitfalls."""
    import html
    import requests
    from rdflib import Graph, Namespace
    from rdflib.namespace import RDF
    try:
        g = Graph()
        g.parse(os.path.join(build_dir, "extension.ttl"), format="turtle")
        rdfxml = g.serialize(format="xml")
    except Exception as e:
        return {"status": "error", "message": f"could not serialise extension.ttl as RDF/XML: {str(e)[:300]}"}
    body = ('<?xml version="1.0" encoding="UTF-8"?><OOPSRequest><OntologyUrl></OntologyUrl>'
            "<OntologyContent><![CDATA[" + rdfxml.replace("]]>", "]]]]><![CDATA[>") + "]]></OntologyContent>"
            "<Pitfalls></Pitfalls><OutputFormat>RDF/XML</OutputFormat></OOPSRequest>")
    last = ""
    for attempt in range(1, tries + 1):
        try:
            r = requests.post(OOPS_URL, data=body.encode("utf-8"), headers={"Content-Type": "application/xml"},
                              timeout=timeout)
            if r.status_code == 200:
                break
            last = f"HTTP {r.status_code}: {r.text[:200]}"
        except Exception as e:
            last = f"{type(e).__name__}: {str(e)[:200]}"
        if attempt < tries:
            time.sleep(30)
    else:
        return {"status": "unreachable", "message": last, "tries": tries}
    try:
        res = Graph()
        res.parse(data=r.text, format="xml")
    except Exception as e:
        return {"status": "error", "message": f"unparseable OOPS! response: {str(e)[:200]} / {r.text[:300]}"}
    # The service can answer HTTP 200 with an error document instead of a scan (seen 5 Dec 2026 for
    # some ontologies): <http://www.oeg-upm.net/oops/unexpected_error>, "OOPS! something went wrong."
    # That is not "no pitfalls", so it is reported as an error.
    from rdflib import Literal, URIRef
    failed = URIRef("http://www.oeg-upm.net/oops/unexpected_error")
    if (failed, None, None) in res:
        said = " ".join(sorted(str(o) for o in res.objects(failed, None) if isinstance(o, Literal)))
        return {"status": "error", "service_error": True,
                "message": "OOPS! answered with an error document instead of a scan: " + said}
    OOPS = Namespace("http://oops.linkeddata.es/def#")
    clean = lambda x: re.sub(r"\s+", " ", html.unescape(html.unescape(str(x or "")))).strip()
    pitfalls = []
    for p in res.subjects(RDF.type, OOPS.pitfall):
        affected = {str(o) for o in res.objects(p, OOPS.hasAffectedElement)}
        for _, pred, node in res.triples((p, None, None)):       # nested groups, e.g. mightNotBeInverseOf
            if str(pred).startswith(str(OOPS)) and (node, OOPS.hasAffectedElement, None) in res:
                affected |= {str(o) for o in res.objects(node, OOPS.hasAffectedElement)}
        pitfalls.append({"code": clean(res.value(p, OOPS.hasCode)), "name": clean(res.value(p, OOPS.hasName)),
                         "importance": clean(res.value(p, OOPS.hasImportanceLevel)),
                         "description": clean(res.value(p, OOPS.hasDescription)),
                         "number_affected": int(res.value(p, OOPS.hasNumberAffectedElements) or 0),
                         "affected": sorted(affected)})
    by = {}
    for p in pitfalls:
        by[p["importance"]] = by.get(p["importance"], 0) + 1
    return {"status": "ok", "pitfalls": sorted(pitfalls, key=lambda x: x["code"]), "by_importance": by}


def oops_error_lines(res):
    """One feedback line per critical pitfall: OOPS!'s own code, name, affected elements and description."""
    if res.get("status") != "ok":
        return []
    out = []
    for p in res["pitfalls"]:
        if p["importance"].lower() != "critical":
            continue
        shown = ", ".join(f"<{a}>" for a in p["affected"][:20]) or f"{p['number_affected']} element(s)"
        more = f" and {len(p['affected']) - 20} more" if len(p["affected"]) > 20 else ""
        out.append(f"ERROR extension.ttl: OOPS! critical pitfall {p['code']} \"{p['name']}\" affects {shown}{more}. "
                   f"{p['description']}")
    return out


# ---------------- all stages ----------------

def validate(build_dir, have_turtle=True, have_json=True, work_dir=None):
    """Run the stages in order. Returns {'errors': [...], 'stages': {...}}; errors are feedback lines."""
    stages, errors = {}, []
    stages["blocks"] = {"turtle": have_turtle, "json": have_json, "ok": have_turtle and have_json}
    if not stages["blocks"]["ok"]:
        errors.append(MISSING_BLOCKS)
    code, errs, warns, _ = run_loader(build_dir, check_only=True)
    stages["loader_check"] = {"ok": code == 0, "errors": len(errs), "warnings": warns}
    errors += errs
    if stages["blocks"]["ok"] and stages["loader_check"]["ok"]:
        code, errs, warns, _ = run_loader(build_dir, check_only=False)
        stages["load"] = {"ok": code == 0, "errors": len(errs), "warnings": warns}
        errors += errs
        if code == 0:
            res = reason(build_dir, work_dir=work_dir)
            stages["reason"] = res
            line = reason_error_line(res)
            if line:
                errors.append(line)
            if CONFIG["oops_in_loop"]:
                o = oops_scan(build_dir)
                stages["oops"] = o
                errors += oops_error_lines(o)
    stages["passed"] = not errors
    return {"errors": errors, "stages": stages}


if __name__ == "__main__":
    out = validate(sys.argv[1].rstrip("/"))
    print(json.dumps(out, indent=2))
