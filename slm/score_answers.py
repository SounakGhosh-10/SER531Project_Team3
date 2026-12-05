"""
Turn a query result into an answer set and score it against the ground truth, by the rules in
slm/answer_keys.json. Used for the rewritten gold queries (method B) and the LLM answerer (method C).

    from score_answers import Scorer
    sc = Scorer()
    gold = sc.gold("T1")                                   # set of tuples from results/gold_r2/T1.csv
    got = sc.answer("T1", variables, rows)                 # rows: lists of cell strings, "" = unbound
    sc.score(gold, got)                                    # exact, precision, recall, f1 and the counts

    python slm/score_answers.py                            # prints the size of every gold answer set
"""
import csv
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DSSTOX = "http://w3id.org/DSSTox/v1/"


def norm_label(s):
    return re.sub(r"\s+", " ", (s or "").strip()).casefold()


def norm_number(s):
    s = (s or "").strip()
    try:
        return repr(round(float(s), 6) + 0.0)
    except ValueError:
        return s


def norm_ref(s):
    s = re.sub(r"\s+", "", s or "")
    try:
        f = float(s)
        return str(int(f)) if f == int(f) else s
    except ValueError:
        return s


class Scorer:
    def __init__(self, keys_path=None):
        with open(keys_path or os.path.join(ROOT, "slm", "answer_keys.json"), encoding="utf-8") as f:
            self.keys = json.load(f)["questions"]
        self.iri_form = {}
        with open(os.path.join(ROOT, "build_pack", "substance_crosswalk.csv"), newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                for i in r["sawgraph_substances"].split():
                    self.iri_form[i] = r["tdb_form"]

    def columns(self, qid):
        """Names of the answer columns, in order (what a query has to return)."""
        return [c["name"] for c in self.keys[qid]["columns"]]

    def _values(self, col, row):
        """Canonical values of one answer column for one row (a list: a name cell may hold several names)."""
        kind, cell = col["kind"], row.get(col["name"], "")
        if kind == "sawgraph_iri":
            return [cell.strip()]
        if kind == "label":
            return [norm_label(cell)]
        if kind == "number":
            return [norm_number(cell)]
        if kind == "reference_number":
            return [norm_ref(cell)]
        if kind == "tdb_compound":
            cell = cell.strip()
            if cell in self.iri_form:
                return [norm_label(self.iri_form[cell])]
            names = [norm_label(n) for n in row.get(col["with"], "").split(" | ") if n.strip()]
            if names:
                return names
            if cell.startswith(DSSTOX):
                return [cell]
            return [norm_label(cell) if cell and not re.match(r"^[a-z][a-z0-9+.-]*:", cell, re.I) else ""]
        raise ValueError(kind)

    def _tuples(self, qid, dict_rows):
        cols = [c for c in self.keys[qid]["columns"] if c["kind"] != "tdb_compound_name"]
        out = set()
        for row in dict_rows:
            combos = [()]
            for c in cols:
                combos = [t + (v,) for t in combos for v in self._values(c, row)]
            out.update(combos)
        return out

    def answer(self, qid, variables, rows):
        """Answer set of a query result, or None if its columns cannot be matched to the key."""
        want = self.columns(qid)
        have = {v.lower(): i for i, v in enumerate(variables)}
        if any(w.lower() in have for w in want):
            index = {w: have.get(w.lower()) for w in want}
        elif len(variables) == len(want):
            index = {w: i for i, w in enumerate(want)}
        else:
            return None
        dict_rows = [{w: ("" if i is None or row[i] is None else str(row[i])) for w, i in index.items()} for row in rows]
        return self._tuples(qid, dict_rows)

    def gold(self, qid, root=ROOT):
        g = self.keys[qid]["gold"]
        path = os.path.join(root, g["file"])
        with open(path, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        return self._tuples(qid, [{k: r.get(src, "") or "" for k, src in g["columns"].items()} for r in rows])

    @staticmethod
    def score(gold, got):
        got = set() if got is None else got
        both = len(gold & got)
        if not gold and not got:
            p = r = f1 = 1.0
        elif not gold or not got:
            p = r = f1 = 0.0
        else:
            p, r = both / len(got), both / len(gold)
            f1 = 2 * p * r / (p + r) if p + r else 0.0
        return {"exact": int(gold == got), "precision": round(p, 6), "recall": round(r, 6), "f1": round(f1, 6),
                "n_gold": len(gold), "n_returned": len(got), "n_both": both}


if __name__ == "__main__":
    sc = Scorer()
    for q in sc.keys:
        try:
            g = sc.gold(q)
            print(q, sc.columns(q), len(g), "gold tuples; self-score", sc.score(g, g)["exact"], "; e.g.", sorted(g)[:2])
        except FileNotFoundError as e:
            print(q, "no gold file yet:", e.filename)
