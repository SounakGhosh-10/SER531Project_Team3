import shutil
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).parent
sys.path.insert(0, str(TESTS.parent.parent))

import kg_diagrams_tbox as kd  # noqa: E402


def load(name):
    g, fmt, problems = kd.parse_file(TESTS / name)
    assert g is not None and problems == []
    return g, kd.extract_tbox(g)


def drawn_counts(tbox):
    dot = kd.draw_tbox(tbox, "test")
    return {kind: kd.count_edges(dot, kind)
            for kind in ("subclass_edge", "objprop_edge", "restriction_edge")}


def test_clean_counts():
    g, tbox = load("clean.ttl")
    assert len(tbox["classes"]) == 5
    assert len(tbox["object_properties"]) == 2
    assert len(tbox["datatype_properties"]) == 2
    assert tbox["unattached"] == []
    assert tbox["skipped"] == []
    assert len(kd.find_individuals(g, tbox)) == 3
    assert drawn_counts(tbox) == {"subclass_edge": 3, "objprop_edge": 2, "restriction_edge": 0}


def test_messy_counts():
    g, tbox = load("messy.ttl")
    names = {tbox["names"][c] for c in tbox["classes"]}
    # Entity, Sample, WaterSample and Lab have no type triple and are inferred
    assert names == {"Entity", "Sample", "WaterSample", "Lab", "Treatment", "Study"}
    assert len(tbox["object_properties"]) == 3
    assert len(tbox["datatype_properties"]) == 3
    assert len(tbox["unattached"]) == 2            # relatedTo and note
    assert [kind for kind, _ in tbox["skipped"]] == ["restriction"]     # the hasValue one
    assert len(kd.find_individuals(g, tbox)) == 1
    # reportedIn has a union domain, so it gives 2 edges; testedAt gives 1
    assert drawn_counts(tbox) == {"subclass_edge": 2, "objprop_edge": 3, "restriction_edge": 2}


def test_restriction_labels():
    _, tbox = load("messy.ttl")
    labels = sorted(label for _, label, _ in tbox["restriction_edges"])
    assert labels == ["reportedIn [1..*]", "∃ testedAt"]


def test_english_label_wins():
    _, tbox = load("clean.ttl")
    assert "Person" in tbox["names"].values()
    assert "Persona" not in tbox["names"].values()


def test_check_catches_a_missing_edge():
    _, tbox = load("clean.ttl")
    dot = kd.draw_tbox(tbox, "test")
    dot.body = [line for line in dot.body if "comment=subclass_edge" not in line]
    with pytest.raises(AssertionError):
        kd.check_edge_counts(dot, tbox, "test")


def test_broken_file_is_logged_not_fixed(tmp_path):
    broken = tmp_path / "in" / "broken.ttl"
    broken.parent.mkdir()
    text = "@prefix ex: <http://example.org/b#> .\nex:A a ex:B\nex:C a ex:D .\n"
    broken.write_text(text)
    g, fmt, problems = kd.parse_file(broken)
    assert g is None
    assert problems[0].startswith("turtle parser: line 3, column")
    assert broken.read_text() == text


@pytest.mark.skipif(shutil.which("dot") is None, reason="Graphviz dot is not installed")
def test_full_run_writes_everything(tmp_path):
    out = tmp_path / "figures"
    kd.main([str(TESTS), "-o", str(out), "--abox", "--highlight-shared", "clean.ttl", "--split-large", "3"])
    for name in ("clean_tbox.pdf", "clean_tbox.svg", "messy_tbox.pdf", "messy_abox.pdf",
                 "stats.csv", "overlap.csv", "figures.tex", "parse_errors.txt", "skipped.txt"):
        assert (out / name).exists(), name
    assert (out / "clean_tbox.pdf").read_bytes().startswith(b"%PDF")
    assert (out / "parse_errors.txt").read_text() == "No parse errors.\n"
    assert len((out / "stats.csv").read_text().splitlines()) == 3
