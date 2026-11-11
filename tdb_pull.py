"""
Pull data from the EPA Drinking Water Treatability Database (TDB).
SER 531 class project.

The site has no bulk download, but its front end uses a JSON API.
The API is session based: you load a page first (contaminant or
contaminant+process) and then the API calls return data for that page.
So everything goes through one requests.Session.

Usage:
    python tdb_pull.py                  # pull everything (skips what is already saved)
    python tdb_pull.py --only 11020     # only these contaminant ids
"""

import argparse
import csv
import html
import json
import os
import re
import sys
import time

import requests

BASE = "https://tdb.epa.gov/tdb"
API = BASE + "/treatability-api/"

# the API returns 404 / an HTML page without these two headers
API_HEADERS = {
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "X-Requested-With": "XMLHttpRequest",
}

OUT_DIR = "tdb_dump"
RAW_DIR = os.path.join(OUT_DIR, "raw")

PAUSE = 0.5        # seconds between requests
MAX_TRIES = 5      # retries per request
PFAS_ID = 11020

# PFOS and PFOA are covered by the PFAS entry but have no CAS line in contDesc.
# Names and CAS numbers checked on EPA CompTox (Nov 2026).
MANUAL_PFAS = [
    ("Perfluorooctanesulfonic acid", "PFOS", "1763-23-1", "CompTox DTXSID3031864"),
    ("Perfluorooctanoic acid", "PFOA", "335-67-1", "CompTox DTXSID8031865"),
]

session = requests.Session()
session.headers["User-Agent"] = "SER531-class-project-tdb-pull (python-requests)"


# ---------------- requests ----------------

def get(url, params=None, want_json=False):
    """GET with a pause before every request and retry with backoff."""
    wait = 2
    for attempt in range(1, MAX_TRIES + 1):
        time.sleep(PAUSE)
        try:
            headers = API_HEADERS if want_json else None
            r = session.get(url, params=params, headers=headers, timeout=120)
            if r.status_code != 200:
                raise Exception("HTTP %d" % r.status_code)
            if want_json:
                # processes with no data rows come back as 200 with an empty body
                if r.content == b"":
                    return None
                if "json" not in r.headers.get("Content-Type", ""):
                    raise Exception("not JSON (got %s)" % r.headers.get("Content-Type"))
                return r.json()
            return r.text
        except Exception as e:
            print("    try %d failed for %s: %s" % (attempt, url, e))
            if attempt == MAX_TRIES:
                raise
            time.sleep(wait)
            wait *= 2


def api(endpoint):
    return get(API + endpoint, want_json=True)


def save_json(path, data):
    # write to a temp file first so a crash never leaves half a file behind
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def cont_file(contid):
    return os.path.join(RAW_DIR, "cont_%s.json" % contid)


def proc_file(contid, contprocid):
    return os.path.join(RAW_DIR, "proc_%s_%s.json" % (contid, contprocid))


# ---------------- pulling ----------------

def pull_contaminant_list():
    path = os.path.join(RAW_DIR, "all_contaminants.json")
    if os.path.exists(path):
        return load_json(path)
    print("Getting contaminant list")
    get(BASE + "/findcontaminant")
    data = api("get-all-contaminants")
    save_json(path, data)
    return data


def pull_contaminant(contid):
    path = cont_file(contid)
    if os.path.exists(path):
        return load_json(path)

    get(BASE + "/contaminant", params={"id": contid})
    data = {
        "overview": api("get-contaminant-overview"),
        "treatments": api("get-contaminant-treatments"),
        "properties": api("get-contaminant-properties"),
        "references": api("get-contaminant-references"),
        "desc_references": api("get-contaminant-desc-references"),
        "fate_and_transport": api("get-contaminant-fate-and-transport"),
    }
    for key in list(data):
        if data[key] is None:
            data[key] = []
            data[key + "_empty_body"] = True
    # make sure the session really gave us this contaminant
    got = data["overview"][0]["contid"] if data["overview"] else None
    if str(got) != str(contid):
        raise Exception("overview came back for contid %s, expected %s" % (got, contid))

    save_json(path, data)
    return data


def pull_process(contid, treatment):
    path = proc_file(contid, treatment["contprocessid"])
    if os.path.exists(path):
        return "skipped"

    name = treatment["treatmentProcessName"]
    # treatmentprocid can be negative, pass it through as is
    get(BASE + "/contaminantprocess", params={
        "treatmentProcId": treatment["treatmentprocid"],
        "id": contid,
        "treatmentName": name,
        "contProcId": treatment["contprocessid"],
    })
    data = {
        "contid": contid,
        "contprocessid": treatment["contprocessid"],
        "treatmentprocid": treatment["treatmentprocid"],
        "treatmentProcessName": name,
        "details_columns": api("get-contaminant-process-details-columns"),
        "summary": api("get-contaminant-process-summary"),
        "references": api("get-contaminant-process-references"),
    }
    # an empty body means there are no data rows, keep a note of that
    for key in ["details_columns", "summary", "references"]:
        if data[key] is None:
            data[key] = []
            data[key + "_empty_body"] = True

    # the summary says which process the session is on, check it matches
    if data["summary"]:
        got = data["summary"][0].get("treatmentProcName")
        if got != name:
            raise Exception("summary came back for '%s', expected '%s'" % (got, name))

    save_json(path, data)
    return "saved %d rows" % len(data["details_columns"])


def pull_all(only_ids):
    failed = []
    contaminants = pull_contaminant_list()
    print("Contaminant list has %d entries" % len(contaminants))

    if only_ids:
        contaminants = [c for c in contaminants if str(c["contid"]) in only_ids]
        print("Only pulling: %s" % ", ".join(str(c["contid"]) for c in contaminants))

    for i, c in enumerate(contaminants, 1):
        contid = c["contid"]
        print("[%d/%d] %s (%s)" % (i, len(contaminants), c["contName"], contid))
        try:
            data = pull_contaminant(contid)
        except Exception as e:
            print("  FAILED: %s" % e)
            failed.append({"contid": contid, "contName": c["contName"], "contprocessid": "",
                           "treatmentProcessName": "", "error": str(e)})
            continue

        for t in data["treatments"]:
            try:
                result = pull_process(contid, t)
                print("  %s: %s" % (t["treatmentProcessName"], result))
            except Exception as e:
                print("  %s: FAILED: %s" % (t["treatmentProcessName"], e))
                failed.append({"contid": contid, "contName": c["contName"],
                               "contprocessid": t["contprocessid"],
                               "treatmentProcessName": t["treatmentProcessName"],
                               "error": str(e)})

    write_csv(os.path.join(OUT_DIR, "failed.csv"), failed,
              ["contid", "contName", "contprocessid", "treatmentProcessName", "error"])
    return failed


# ---------------- cleaning ----------------

def clean(value):
    """Tooltip cells -> title text. Other HTML -> tags stripped."""
    if value is None:
        return ""
    value = str(value)
    if "<" not in value:
        return html.unescape(value).strip()
    titles = re.findall(r'title="([^"]*)"', value)
    if titles:
        return html.unescape("; ".join(titles)).strip()
    # block tags become spaces, inline ones (like <sub>) just go away
    text = re.sub(r"(?i)<\s*(br|/p|/li|/div|/tr|/td)[^>]*>", " ", value)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def split_removal(raw):
    """'>99' -> ('>', '99'). If it doesn't parse, the number stays blank."""
    text = clean(raw)
    # footnote marks like '#' or '*' at the end are not part of the number
    m = re.match(r"^(>=|<=|>|<|~|≥|≤)?\s*(-?\d+(?:\.\d+)?)\s*[#*]*$", text)
    if m:
        return (m.group(1) or ""), m.group(2)
    return "", ""


# ---------------- PFAS member list ----------------

# e.g. "Perfluorooctanesulfonamide (PFOSA): CAS No. 754-91-6, an 8-carbon compound"
# some CAS numbers in the page use en dashes instead of hyphens
PFAS_LINE = re.compile(r"^(?P<name>.+)\((?P<acr>[^()]+)\)\s*:\s*CAS No\.\s*(?P<cas>\d+[-–‑]\d+[-–‑]\d)\b")


def parse_pfas_desc(cont_desc):
    rows = []
    seen = set()
    # every compound is its own <li>
    for chunk in re.split(r"(?i)<li>", cont_desc)[1:]:
        chunk = re.split(r"(?i)</li>|</ul>|<ul>", chunk)[0]
        line = clean(chunk)
        if not line or line.endswith(":"):
            continue  # empty or a group header like "Carboxylic acids:"
        m = PFAS_LINE.match(line)
        if m:
            cas = re.sub(r"[–‑]", "-", m.group("cas"))
            row = {"name": m.group("name").strip(), "acronym": m.group("acr").strip(),
                   "cas": cas, "source": "contDesc", "raw_line": line}
        else:
            row = {"name": "", "acronym": "", "cas": "", "source": "UNPARSED", "raw_line": line}
        # the page lists a couple of compounds twice
        key = (row["acronym"], row["cas"], row["raw_line"] if row["source"] == "UNPARSED" else "")
        if key in seen:
            continue
        seen.add(key)
        rows.append(row)

    have = {r["acronym"] for r in rows}
    for name, acr, cas, note in MANUAL_PFAS:
        if acr not in have:
            rows.append({"name": name, "acronym": acr, "cas": cas,
                         "source": "added manually", "raw_line": "not in contDesc; " + note})
    return rows


# ---------------- building CSVs ----------------

def write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def build_csvs():
    """Rebuild every CSV from what is in raw/, so resumed runs are complete too."""
    contaminants = load_json(os.path.join(RAW_DIR, "all_contaminants.json"))
    names = {c["contid"]: c["contName"] for c in contaminants}

    cont_rows, treat_rows, prop_rows, removal_rows, pfas_rows = [], [], [], [], []

    for c in contaminants:
        contid = c["contid"]
        path = cont_file(contid)
        row = dict(c)
        row["pulled"] = os.path.exists(path)
        if not row["pulled"]:
            cont_rows.append(row)
            continue
        data = load_json(path)

        ov = data["overview"][0] if data["overview"] else {}
        row["treatmentSummary"] = clean(ov.get("treatmentSummary"))
        row["contDesc"] = clean(ov.get("contDesc"))
        # for PFAS the dtxsid field is a link to a CompTox list, not a DTXSID
        dtx = ov.get("dtxsid") or ""
        if dtx.startswith("http"):
            row["dtxsid"] = ""
            row["comptox_link"] = dtx
        else:
            row["dtxsid"] = dtx
            row["comptox_link"] = ""
        row["num_treatments"] = len(data["treatments"])
        cont_rows.append(row)

        if contid == PFAS_ID and ov.get("contDesc"):
            pfas_rows = parse_pfas_desc(ov["contDesc"])

        for t in data["treatments"]:
            treat_rows.append({
                "contid": contid, "contName": names[contid],
                "contprocessid": t["contprocessid"], "treatmentprocid": t["treatmentprocid"],
                "treatmentProcessName": t["treatmentProcessName"],
                "summaryDesc": clean(t.get("summaryDesc")), "fullDesc": clean(t.get("fullDesc")),
                "pulled": os.path.exists(proc_file(contid, t["contprocessid"])),
            })

        for p in data["properties"]:
            prop_rows.append({
                "contid": contid, "contName": names[contid], "propid": p.get("propid"),
                "parameter": clean(p.get("parameter")), "value": clean(p.get("value")),
                "value_raw": p.get("value"), "units": clean(p.get("units")),
                "condition": clean(p.get("condition")), "refNumber": p.get("refNumber"),
            })

        for t in data["treatments"]:
            ppath = proc_file(contid, t["contprocessid"])
            if not os.path.exists(ppath):
                continue
            proc = load_json(ppath)
            for d in proc["details_columns"]:
                raw = dict(zip(d["columnNamesList"], d["detailsList"]))
                cleaned = {k: clean(v) for k, v in raw.items()}
                qual, num = split_removal(raw.get("REMOVAL"))
                removal_rows.append({
                    "contid": contid, "contName": names[contid],
                    "contprocessid": t["contprocessid"],
                    "treatmentProcess": t["treatmentProcessName"],
                    "form_of_contaminant": cleaned.get("FORM_OF_CONTAMINANT", ""),
                    "removal_raw": raw.get("REMOVAL", ""),
                    "removal_qualifier": qual, "removal_value": num,
                    "removal_type": cleaned.get("REMOVAL_TYPE", ""),
                    "scale": cleaned.get("SCALE", ""), "water": cleaned.get("WATER", ""),
                    "reference_number": cleaned.get("REFERENCE_NUMBER", ""),
                    "author": cleaned.get("AUTHOR", ""), "year": cleaned.get("YEAR", ""),
                    "all_fields": json.dumps(raw, ensure_ascii=False),
                    "all_fields_clean": json.dumps(cleaned, ensure_ascii=False),
                })

    write_csv(os.path.join(OUT_DIR, "contaminants.csv"), cont_rows,
              ["contid", "contName", "synonymName", "synonymDisplay", "casNumber", "contType",
               "dtxsid", "comptox_link", "num_treatments", "pulled", "treatmentSummary", "contDesc"])
    write_csv(os.path.join(OUT_DIR, "treatments.csv"), treat_rows,
              ["contid", "contName", "contprocessid", "treatmentprocid", "treatmentProcessName",
               "pulled", "summaryDesc", "fullDesc"])
    write_csv(os.path.join(OUT_DIR, "properties.csv"), prop_rows,
              ["contid", "contName", "propid", "parameter", "value", "value_raw", "units",
               "condition", "refNumber"])
    write_csv(os.path.join(OUT_DIR, "removal_data.csv"), removal_rows,
              ["contid", "contName", "contprocessid", "treatmentProcess", "form_of_contaminant",
               "removal_raw", "removal_qualifier", "removal_value", "removal_type", "scale",
               "water", "reference_number", "author", "year", "all_fields", "all_fields_clean"])
    if pfas_rows:
        write_csv(os.path.join(OUT_DIR, "pfas_compounds.csv"), pfas_rows,
                  ["name", "acronym", "cas", "source", "raw_line"])

    return cont_rows, treat_rows, removal_rows, pfas_rows


# ---------------- summary ----------------

def print_summary(cont_rows, treat_rows, removal_rows, pfas_rows, failed):
    print("\n================ SUMMARY ================")
    pulled = [c for c in cont_rows if c["pulled"]]
    print("Contaminants pulled: %d of %d" % (len(pulled), len(cont_rows)))
    print("Treatment processes: %d (%d pulled)" % (len(treat_rows), sum(t["pulled"] for t in treat_rows)))
    print("Removal data rows:   %d" % len(removal_rows))
    print("Failed this run:     %d" % len(failed))

    # rows per contaminant and process
    counts = {}
    for r in removal_rows:
        key = (r["contName"], r["treatmentProcess"])
        counts[key] = counts.get(key, 0) + 1
    print("\nRows per contaminant and process:")
    last = None
    for t in treat_rows:
        if not t["pulled"]:
            continue
        if t["contName"] != last:
            total = sum(n for (cn, _), n in counts.items() if cn == t["contName"])
            print("  %s  (total %d)" % (t["contName"], total))
            last = t["contName"]
        print("      %6d  %s" % (counts.get((t["contName"], t["treatmentProcessName"]), 0),
                                 t["treatmentProcessName"]))

    # PFAS forms vs. the compound list
    pfas = [r for r in removal_rows if str(r["contid"]) == str(PFAS_ID)]
    if not pfas:
        return
    forms = {}
    for r in pfas:
        f = r["form_of_contaminant"].strip()
        forms[f] = forms.get(f, 0) + 1
    cas_by_acr = {p["acronym"]: p["cas"] for p in pfas_rows if p["cas"]}
    matched = [f for f in forms if f in cas_by_acr]
    unmatched = [f for f in forms if f not in cas_by_acr]

    print("\nPFAS: %d distinct FORM_OF_CONTAMINANT values" % len(forms))
    print("  map to a CAS via pfas_compounds.csv (exact acronym match): %d values, %d rows"
          % (len(matched), sum(forms[f] for f in matched)))
    print("  do NOT map: %d values, %d rows" % (len(unmatched), sum(forms[f] for f in unmatched)))
    print("\n  Unmatched values (rows):")
    for f in sorted(unmatched, key=lambda x: -forms[x]):
        print("      %5d  %r" % (forms[f], f))

    unparsed = [p for p in pfas_rows if p["source"] == "UNPARSED"]
    print("\n  pfas_compounds.csv: %d parsed from contDesc, %d added manually, %d UNPARSED"
          % (sum(p["source"] == "contDesc" for p in pfas_rows),
             sum(p["source"] == "added manually" for p in pfas_rows), len(unparsed)))
    for p in unparsed:
        print("      UNPARSED: %s" % p["raw_line"])


def main():
    parser = argparse.ArgumentParser(description="Pull the EPA TDB through its JSON API")
    parser.add_argument("--only", nargs="+", help="only pull these contaminant ids")
    args = parser.parse_args()

    os.makedirs(RAW_DIR, exist_ok=True)
    failed = pull_all(set(args.only) if args.only else None)
    results = build_csvs()
    print_summary(*results, failed)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console + odd characters
    main()
