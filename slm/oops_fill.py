"""
Fill in the OOPS! pitfall scan for metrics files whose scan did not get an answer from the service.

    python slm/oops_fill.py results/metrics_r2          # every *.json in the folder
    python slm/oops_fill.py results/metrics_r2 --probe  # only report whether the service answers
    python slm/oops_fill.py results/metrics_r2 --recheck-empty   # also scan again where a scan came back with no pitfalls

The scan is the call the evaluation itself makes (validate.oops_scan on the copy of extension.ttl
that was evaluated). Only A_valid.oops and A_valid.oops_by_importance are replaced, and the time is
recorded in A_valid.oops_filled. Files whose scan already succeeded are left alone.

--recheck-empty exists because the service sometimes answers with an error document ("OOPS! something
went wrong") that older code read as "no pitfalls". It scans those files again and records what the
service says now: a scan with no pitfalls, or status "error".
"""
import argparse
import glob
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("metrics_dir")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--recheck-empty", action="store_true")
    args = ap.parse_args()
    todo = []
    for path in sorted(glob.glob(os.path.join(args.metrics_dir, "*.json"))):
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
        a = m.get("A_valid") or {}
        o = a.get("oops") or {}
        empty = o.get("status") == "ok" and not o.get("pitfalls")
        if a.get("extension_parses") and (o.get("status") != "ok" or (args.recheck_empty and empty)):
            todo.append((path, m))
    print(f"{len(todo)} file(s) without an OOPS! result in {args.metrics_dir}")
    if not todo:
        return
    filled = 0
    for path, m in todo:
        src = m.get("work_dir") or m.get("build_dir")
        res = validate.oops_scan(src, timeout=120, tries=1)
        print(f"{m['builder']}: {res.get('status')} {res.get('by_importance') or res.get('message', '')[:120]}", flush=True)
        if res.get("status") == "unreachable":
            print("the service does not answer; stopping")
            break
        if res.get("status") != "ok" and not res.get("service_error"):
            continue
        if args.probe:
            print("the service answers")
            return
        m["A_valid"]["oops"] = res
        m["A_valid"]["oops_by_importance"] = res.get("by_importance") if res.get("status") == "ok" else None
        m["A_valid"]["oops_filled"] = time.strftime("%Y-%m-%d %H:%M:%S %Z")
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(m, f, indent=2, default=str)
        os.replace(tmp, path)
        filled += 1
    print(f"filled {filled} of {len(todo)}")


if __name__ == "__main__":
    main()
