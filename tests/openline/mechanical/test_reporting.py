"""Calculation sheets, incomplete studies and shared tabular results."""

import csv
import json
from pathlib import Path
from xml.etree.ElementTree import fromstring
from zipfile import ZipFile

import pytest

from openline import drawing, mechanical, reporting
from openline import units as u
from openline.limits import axial
from openline.structures.members import Behavior

from .test_coupled import SINGLE, STRING, span, steel
from .test_equilibrium import bar, beam
from .test_study import case


def test_report_keeps_incomplete_cases_and_check_origins(tmp_path: Path) -> None:
    tower = bar(Behavior.TENSION_ONLY)
    study = mechanical.study(tower, (case("Pull <> &", 20), case("Push", -10)), order=2)
    checks = axial.check(study)
    assert checks.missing
    book = reporting.structural(
        study,
        checks,
        title="<Title>",
        revision="Rev. 03",
        basis="Test <basis>",
        assumptions=("Test & review",),
    )
    book.save(tmp_path / "result.html")
    body = (tmp_path / "result.html").read_text(encoding="utf8")
    assert "&lt;Title&gt;" in body
    assert "Test &amp; review" in body
    assert "Pull &lt;&gt; &amp;" in body
    assert "1 of 2 cases solved" in body
    assert 'class="failed"' in body
    assert 'class="missing"' in body
    assert "Member cuts" in body
    book.save(tmp_path / "book.zip")
    with ZipFile(tmp_path / "book.zip") as archive:
        assert archive.testzip() is None
        assert {
            "report.html",
            "checks.csv",
            "drilling.csv",
            "components.csv",
            "tables.csv",
            "stays.csv",
            "welds.csv",
            "cores.csv",
            "reinforcement.csv",
        } <= set(archive.namelist())
        rows = list(csv.DictReader(archive.read("checks.csv").decode("utf8").splitlines()))
        assert any(row["Status"] == "missing" and not row["Ratio"] for row in rows)
        evaluated = next(row for row in rows if row["Ratio"])
        assert float(evaluated["Ratio"]) == pytest.approx(
            float(evaluated["Demand SI"]) / float(evaluated["Resistance SI"])
        )
        assert evaluated["Unit"]
        member = next(row for row in rows if row["Kind"] == "member" and row["Ratio"])
        assert float(member["Axial N"]) == pytest.approx(20)
        assert member["Joint"] == ""
        joint = next(row for row in rows if row["Kind"] == "connection")
        assert abs(float(joint["Across N"])) == pytest.approx(20)
        assert joint["Axial N"] == ""
        assert isinstance(json.loads(evaluated["Inputs"]), list)
    book.save(tmp_path / "table.csv")
    with (tmp_path / "table.csv").open(encoding="utf8", newline="") as stream:
        data = list(csv.DictReader(stream))
    assert any(row["Table"] == "Equilibrium" and row["Value"] == "failed" for row in data)
    assert any(row["Table"] == "Design checks" and row["Value"] == "missing" for row in data)
    with pytest.raises(ValueError, match="same response"):
        reporting.structural(study.response("Pull <> &"), checks)
    with pytest.raises(ValueError, match="extension"):
        book.save(tmp_path / "invalid.txt")


def test_structural_sheets_and_report(tmp_path: Path) -> None:
    tower = beam()
    force = mechanical.LoadCase(name="Tip <load>", loads=(mechanical.Load(joint="B", up=u.n(-10)),))
    coarse, fine = (mechanical.analyze(tower, force, divisions=d) for d in (2, 4))
    pictures = (
        drawing.loads(coarse),
        drawing.connection(coarse, "A"),
        drawing.convergence((fine, coarse), joint="B"),
    )
    for pic in pictures:
        fromstring(pic.svg())
        assert "Tip &lt;load&gt;" in pic.svg()
    with pytest.raises(ValueError, match="wire support"):
        drawing.swing(coarse)
    with pytest.raises(ValueError, match="distinct"):
        drawing.convergence((coarse, coarse), joint="A")
    with pytest.raises(ValueError, match="case"):
        drawing.convergence((coarse, mechanical.analyze(tower, case("Load", 10))), joint="B")
    book = reporting.structural(coarse, drawings=pictures, modes=mechanical.modes(tower, count=2))
    book.save(tmp_path / "result.html")
    result = (tmp_path / "result.html").read_text(encoding="utf8")
    assert "Vibration and participating mass" in result
    assert "Actions on foundations" in result
    assert result.count("<svg ") == len(pictures)
    pytest.importorskip("resvg_py")
    mpl = pytest.importorskip("matplotlib")
    with mpl.rc_context({"figure.constrained_layout.use": True, "savefig.bbox": "tight"}):
        book.save(tmp_path / "result.pdf")
        assert mpl.rcParams["savefig.bbox"] == "tight"
    pdf = (tmp_path / "result.pdf").read_bytes()
    assert pdf.startswith(b"%PDF-")
    assert pdf.count(b"/Type /Page ") >= len(pictures) + 2
    assert pdf.rstrip().endswith(b"%%EOF")


def test_report_for_unsolved_structure(tmp_path: Path) -> None:
    invalid = mechanical.LoadCase(name="Absent", loads=(mechanical.Load(joint="X", up=u.n(-10)),))
    study = mechanical.study(beam(), (invalid,))
    path = tmp_path / "missing.html"
    reporting.structural(study).save(path)
    text = path.read_text(encoding="utf8")
    assert "0 of 1 cases solved" in text
    assert "unknown joint" in text
    assert "Unresolved inputs" in text
    assert study.incomplete[0].issues[0].reason == "unknown joint X"
    assert "Member cuts" not in text


def test_suspended_wire_report(tmp_path: Path) -> None:
    tower = steel(SINGLE)
    wire = span(tower, STRING)
    response = mechanical.analyze(tower, mechanical.LoadCase(name="Pull", loads=(wire,)))
    picture = drawing.swing(response)
    fromstring(picture.svg())
    assert "Leg 1" in picture.svg()
    book = reporting.structural(response, drawings=(picture,))
    book.save(tmp_path / "line.html")
    text = (tmp_path / "line.html").read_text(encoding="utf8")
    assert "Installed wires" in text
    assert "Tern" in text
    assert "Wire pulls" in text
    assert "Support forces" in text


def test_summary_labels_assumptions_and_distinguishes_missing_checks(tmp_path: Path) -> None:
    from dataclasses import replace

    tower = replace(beam(), assumptions=("Proposed steel",))
    r = mechanical.analyze(tower, case("Pull", 20))
    scores = axial.check(r)
    short = reporting.structural(r, scores, summary=True)
    short.save(tmp_path / "summary.html")
    text = (tmp_path / "summary.html").read_text(encoding="utf8")
    assert "Proposed steel" in text
    assert "Governing checks by case" in text
    assert "Checks without a result" in text
    assert "Member cuts" not in text
