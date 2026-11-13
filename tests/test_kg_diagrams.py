import shutil
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest

TESTS = Path(__file__).parent
sys.path.insert(0, str(TESTS.parent))

import kg_diagrams as kd  # noqa: E402

STYLE = kd.load_style(TESTS.parent / "style.yaml")

# what tests/manufacturer.ttl contains, counted by hand
NODES = {"class": 15, "individual": 8, "literal": 6, "datatype": 0}
EDGES = {"subclass": 13, "restriction": 1, "type": 8, "object": 7, "data": 6,
         "class_property": 0, "class_datatype": 0}


def make_diagram(text=None, max_individuals=40, tmp_path=None):
    path = TESTS / "manufacturer.ttl"
    if text is not None:
        path = tmp_path / "small.ttl"
        path.write_text(text)
    g, fmt, problems = kd.parse_file(path)
    assert g is not None and problems == []
    kg = kd.extract_kg(g)
    kept, cut = kd.most_connected(kg, max_individuals)
    file_style = kd.style_for_file(STYLE, path.stem, kg)
    diagram = kd.build_diagram(g, kg, set(kept), file_style, STYLE)
    return g, kg, kept, cut, file_style, diagram


def test_manufacturer_counts():
    g, kg, kept, cut, file_style, diagram = make_diagram()
    dot = kd.to_dot(diagram, "manufacturer", STYLE)
    counted = kd.count_in_dot(dot)
    assert {kind: counted[kind] for kind in NODES} == NODES
    assert {kind: counted[kind] for kind in EDGES} == EDGES
    assert kd.expected_counts(kg, kept, cut) == {**NODES, **EDGES}
    assert kg["skipped"] == []


def test_colours_and_legend():
    g, kg, kept, cut, file_style, diagram = make_diagram()
    assert file_style["local_namespace"] == "http://example.org/mfg#"
    fills = {node["text"]: node["fill"] for node in diagram["nodes"] if node["kind"] in ("class", "individual")}
    assert fills["generically dependent continuant"] == "#d5e8d4"      # BFO
    assert fills["Information Content Entity"] == "#ffe6cc"            # IOF Core
    assert fills["Physical Location Identifier"] == "#dae8fc"          # local
    assert fills["Acme Machining"] == "#e1d5e7"                        # individual
    # only the categories that are present, in the order of style.yaml
    assert [text for text, _, _ in diagram["legend"]] == ["BFO Class", "IOF Core Class", "Domain Class", "individual"]


def test_labels():
    g, kg, kept, cut, file_style, diagram = make_diagram()
    assert kd.split_words("PhysicalLocationIdentifier") == "Physical Location Identifier"
    assert kd.split_words("NAICSClassifier") == "NAICS Classifier"
    assert kd.split_words("has_postal-address") == "has postal address"
    literals = {(node["text"], node["datatype"]) for node in diagram["nodes"] if node["kind"] == "literal"}
    assert ("1984", "<xsd:gYear>") in literals
    assert ("Acme Machining LLC", "@en") in literals
    assert ("info@acme.example", "") in literals
    notes = {edge["label"]: edge["note"] for edge in diagram["edges"] if edge["kind"] == "object"}
    assert notes["has Postal Address"] == "sub-property of has Identifier"
    assert notes["has NAICS Classifier"] == ""
    assert [edge["label"] for edge in diagram["edges"] if edge["kind"] == "restriction"] == ["∃ has Postal Address"]


def test_truncation_keeps_the_most_connected():
    g, kg, kept, cut, file_style, diagram = make_diagram(max_individuals=3)
    assert len(kept) == 3 and len(cut) == 5
    assert kept[0].endswith("#acme")                 # 8 links, far more than anything else
    counted = kd.count_in_dot(kd.to_dot(diagram, "manufacturer", STYLE))
    kd.check_counts(kd.expected_counts(kg, kept, cut), counted, "test")
    assert counted["individual"] == 3
    assert counted["class"] == 15                    # the classes all stay


def test_check_catches_a_missing_edge():
    g, kg, kept, cut, file_style, diagram = make_diagram()
    dot = kd.to_dot(diagram, "manufacturer", STYLE)
    dot.body = [line for line in dot.body if "comment=type_edge" not in line]
    with pytest.raises(AssertionError):
        kd.check_counts(kd.expected_counts(kg, kept, cut), kd.count_in_dot(dot), "test")


def test_no_individuals_draws_the_properties(tmp_path):
    text = """
    @prefix ex: <http://example.org/s#> .
    @prefix owl: <http://www.w3.org/2002/07/owl#> .
    @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
    @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
    ex:Study a owl:Class . ex:Process a owl:Class .
    ex:uses a owl:ObjectProperty ; rdfs:domain ex:Study ; rdfs:range ex:Process .
    ex:year a owl:DatatypeProperty ; rdfs:domain ex:Study ; rdfs:range xsd:gYear .
    ex:note a owl:DatatypeProperty .
    """
    g, kg, kept, cut, file_style, diagram = make_diagram(text, tmp_path=tmp_path)
    counted = kd.count_in_dot(kd.to_dot(diagram, "small", STYLE))
    assert counted["class"] == 2 and counted["datatype"] == 1
    assert counted["class_property"] == 1 and counted["class_datatype"] == 1
    assert [kd.local_name(p) for p in kg["unplaced_properties"]] == ["note"]


def test_broken_file_is_logged_not_fixed(tmp_path):
    broken = tmp_path / "broken.ttl"
    text = "@prefix ex: <http://example.org/b#> .\nex:A a ex:B\nex:C a ex:D .\n"
    broken.write_text(text)
    g, fmt, problems = kd.parse_file(broken)
    assert g is None
    assert problems[0].startswith("turtle parser: line 3, column")
    assert broken.read_text() == text


@pytest.mark.skipif(shutil.which("dot") is None, reason="Graphviz dot is not installed")
def test_full_run_with_drawio(tmp_path):
    src = tmp_path / "in"
    src.mkdir()
    shutil.copy(TESTS / "manufacturer.ttl", src / "manufacturer.ttl")
    (src / "broken.ttl").write_text("@prefix ex: <http://example.org/b#> .\nex:A a ex:B\n")
    out = tmp_path / "figures"
    kd.main([str(src), "-o", str(out), "--drawio"])
    for name in ("manufacturer.pdf", "manufacturer.svg", "manufacturer.drawio",
                 "stats.csv", "figures.tex", "parse_errors.txt", "skipped.txt", "truncated.txt"):
        assert (out / name).exists(), name
    assert not (out / "broken.pdf").exists()
    assert (out / "manufacturer.pdf").read_bytes().startswith(b"%PDF")
    assert "broken.ttl: turtle parser: line" in (out / "parse_errors.txt").read_text()

    # the draw.io file is well-formed and has the same nodes and edges
    mxfile = ElementTree.parse(out / "manufacturer.drawio").getroot()
    assert mxfile.tag == "mxfile"
    counted = kd.count_in_drawio(mxfile)
    assert {kind: counted[kind] for kind in NODES} == NODES
    assert {kind: counted[kind] for kind in EDGES} == EDGES
    ids = {cell.get("id") for cell in mxfile.iter("mxCell")}
    for cell in mxfile.iter("mxCell"):
        if cell.get("edge") == "1":
            assert cell.get("source") in ids and cell.get("target") in ids
            assert "edgeStyle=orthogonalEdgeStyle" in cell.get("style")
        if cell.get("vertex") == "1":
            assert float(cell.find("mxGeometry").get("width")) > 0
