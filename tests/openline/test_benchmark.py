"""Closed-form elastic results for the truss example and an offset knee."""

import runpy
from dataclasses import replace
from math import sqrt
from pathlib import Path

import pytest

from openline import mechanical
from openline import units as u
from openline.limits import axial
from openline.materials import StructuralSteel
from openline.mechanical.results import Study
from openline.structures import Ground, Tower
from openline.structures.connections import (
    Attachment,
    Connection,
    Incidence,
    Inventory,
    Restraint,
)
from openline.structures.geometry import Point
from openline.structures.members import Behavior
from openline.structures.panels import Body
from openline.structures.schedule import AtJoint, Component, Cylinder, OnMember, Piece, Schedule
from openline.structures.sections import Rectangle

_LENGTH = 6.0
_AREA = 0.010 * (2 * 0.100 - 0.010)
_EA = 210e9 * _AREA


@pytest.fixture(scope="module")
def truss(root: Path) -> Study:
    study = runpy.run_path(str(root / "examples/lines/benchmark.py"))["study"]
    assert isinstance(study, Study)
    assert study.converged
    return study


@pytest.mark.parametrize("dead", [False, True])
def test_leg_and_tie_forces_from_joint_equilibrium(truss: Study, dead: bool) -> None:
    # The bars distribute half their weight to each end. Three ends meet
    # at each vertex so a quarter of the total acts at the apex.
    force = 6 * _LENGTH * _AREA * 7850 * 9.80665 if dead else 60_000
    apex = force / 4 if dead else force
    result = truss.response("Steel weight" if dead else "Vertical")
    for foot in "ABC":
        assert result.reaction(foot).up.si == pytest.approx(force / 3)
        assert result.member(foot + "D").axial.si == pytest.approx(-apex / sqrt(6))
    for tie in ("AB", "BC", "AC"):
        assert result.member(tie).axial.si == pytest.approx(apex / (3 * sqrt(6)))
    # Virtual work sums N*n*L/EA over three legs and three ties.
    drop = apex * _LENGTH / _EA * (3 / 6 + 3 / 54)
    assert result.displacement("D").up.si == pytest.approx(-drop)


def test_specified_limits_cover_each_bar_and_incidence(truss: Study) -> None:
    checks = axial.check(truss.response("Vertical"))
    assert not checks.missing
    assert not checks.failed
    assert len(checks.checks) == 6 + 12
    assert checks.member("AD").utilization == pytest.approx(60 / (40 * sqrt(6)))
    assert checks.utilization == pytest.approx(60 / (35 * sqrt(6)))


@pytest.mark.parametrize("sign", [1, -1])
def test_lateral_pull_and_reversal(truss: Study, sign: int) -> None:
    # Overturning about A is resisted entirely by B. C is on the bisector.
    lateral = truss.response("Lateral")
    assert isinstance(lateral.case, mechanical.LoadCase)
    case = mechanical.Combination(name="Pull", cases=((sign, lateral.case),))
    result = mechanical.analyze(truss.structure, case, divisions=4)
    force = sign * 15_000
    couple = force * sqrt(2 / 3)
    assert result.reaction("A").across.si == pytest.approx(-force)
    assert result.reaction("A").up.si == pytest.approx(-couple)
    assert result.reaction("B").up.si == pytest.approx(couple)
    assert result.reaction("C").up.si == pytest.approx(0, abs=1e-9)
    assert result.member("AD").axial.si == pytest.approx(force)
    assert result.member("BD").axial.si == pytest.approx(-force)
    assert result.member("AB").axial.si == pytest.approx(force / 2)
    for mark in ("CD", "AC", "BC"):
        assert result.member(mark).axial.si == pytest.approx(0, abs=1e-9)
    movement = result.displacement("D").across.si
    assert movement == pytest.approx((1 + 1 + 0.25) * force * _LENGTH / _EA)
    assert movement == pytest.approx(sign * lateral.displacement("D").across.si)


def test_explicit_and_projected_stations(truss: Study) -> None:
    tower = truss.structure
    member = tower.pieces["AB"]
    point = member.start.moved(u.m(2), u.mm(50))
    incidence = Incidence("AB", "through", attachment=Attachment.PINNED)
    joint = Connection(mark="S", name="Mount", point=point, members=(incidence,))
    assert joint.station(member) == u.m(2)
    assert joint.offset(member) == joint.eccentricity(member) == u.mm(50)
    offset = replace(joint, members=(replace(incidence, station=u.m(3)),))
    assert offset.station(member) == u.m(3)
    assert offset.eccentricity(member).si == pytest.approx(sqrt(1 + 0.05**2))
    with pytest.raises(ValueError, match="does not participate"):
        joint.station(tower.pieces["AC"])
    with pytest.raises(ValueError, match="interior station"):
        replace(joint, point=member.start).station(member)
    with pytest.raises(ValueError, match="interior station"):
        replace(joint, members=(replace(incidence, station=u.m(7)),)).station(member)


def test_weight_attachments_are_checked_against_the_inventory(truss: Study) -> None:
    tower = truss.structure
    a = tower.pieces["AB"].start
    cylinder = Cylinder(a, a.raised(u.mm(200)), radius=u.mm(20))
    part = Component(mark="K", name="Fitting", group="Fixtures", shapes=(cylinder,), mass=u.kg(12))
    with pytest.raises(ValueError, match="supporting joint"):
        AtJoint(" ")
    with pytest.raises(ValueError, match="supporting member"):
        OnMember("", u.m(0))
    for invalid in (-1.0, float("inf"), float("nan")):
        with pytest.raises(ValueError, match="nonnegative station"):
            OnMember("AB", u.m(invalid))
    with pytest.raises(ValueError, match="unknown joint"):
        Inventory(components=(replace(part, attachment=AtJoint("X")),))
    for invalid_mount, reason in (
        (OnMember("X", u.m(0)), "unknown piece"),
        (OnMember("AB", u.m(6.1)), "station outside"),
    ):
        inventory = Inventory(components=(replace(part, attachment=invalid_mount),))
        with pytest.raises(ValueError, match=reason):
            replace(tower, inventory=inventory)
    for mount in (AtJoint("A"), OnMember("AB", u.m(0)), OnMember("AB", u.m(6))):
        inventory = Inventory(
            components=(replace(part, attachment=mount),), connections=tower.connections
        )
        assert replace(tower, inventory=inventory).components["K"].attachment == mount


def _knee() -> Tower[Ground]:
    """Fixed post, a rigid 200 mm knee offset and a horizontal cantilever."""
    a = Point(u.m(0), u.m(0), u.m(0))
    b = a.raised(u.m(4))
    c = b.moved(u.m(0.2), u.m(0))
    d = c.moved(u.m(2), u.m(0))
    steel = Schedule(
        group="Bracket",
        material=StructuralSteel,
        density=StructuralSteel.density,
        pieces=tuple(
            Piece.straight(
                start,
                end,
                mark=mark,
                role="chord",
                section=Rectangle(u.mm(100), u.mm(100)),
                behavior=Behavior.FLEXURAL,
            )
            for mark, start, end in (("P", a, b), ("H", c, d))
        ),
    )
    rigid = Attachment.RIGID
    fixed = Restraint(
        across=True,
        along=True,
        up=True,
        rotation_across=True,
        rotation_along=True,
        rotation_up=True,
    )
    joints = (
        Connection(
            mark="A",
            name="Base",
            point=a,
            restraint=fixed,
            members=(Incidence("P", "start", attachment=rigid),),
        ),
        Connection(
            mark="B",
            name="Knee",
            point=b,
            members=(
                Incidence("P", "end", attachment=rigid),
                Incidence("H", "start", attachment=rigid, rigid_offset=True),
            ),
        ),
        Connection(
            mark="D",
            name="Tip",
            point=d,
            members=(Incidence("H", "end", attachment=rigid),),
        ),
    )
    return Tower(
        name="Offset bracket",
        datum=Ground((u.m(0),)),
        supports=(),
        voltages=(),
        line_angles=(),
        bases=(),
        legs=(),
        body=(Body(construction=steel),),
        crossarms=(),
        peaks=(),
        head=(),
        inventory=Inventory(connections=joints),
    )


@pytest.mark.parametrize("divisions", [1, 3, 9])
def test_offset_knee_force_and_virtual_work(divisions: int) -> None:
    frame = _knee()
    post, arm, reach = 4.0, 2.0, 2.2
    ea, ei = 210e9 * 0.1**2, 210e9 * 0.1**4 / 12
    force = 1_000
    case = mechanical.LoadCase(name="Tip", loads=(mechanical.Load(joint="D", up=u.n(-force)),))
    result = mechanical.analyze(frame, case, divisions=divisions)
    assert result.reaction("A").up.si == pytest.approx(force)
    assert result.reaction("A").moment_along.si == pytest.approx(-force * reach)
    assert result.member("P").axial.si == pytest.approx(-force)
    # The full reach loads the post. Only the flexible arm contributes
    # bending energy on the horizontal leg.
    drop = force * (post / ea + (reach**2 * post + arm**3 / 3) / ei)
    assert result.displacement("D").up.si == pytest.approx(-drop, rel=1e-9)
    assert result.displacement("B").across.si == pytest.approx(force * reach * post**2 / (2 * ei))
