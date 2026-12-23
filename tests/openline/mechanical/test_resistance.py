"""Member resistance equations with separate published and analytical checks."""

import math
from dataclasses import replace

import pytest

from openline import mechanical as mech
from openline import units as u
from openline.limits import asce10, axial, foundations, serviceability
from openline.limits.results import Status
from openline.materials import StructuralSteel
from openline.mechanical.results import CaseResult, Study, SupportResult
from openline.structures import Ground, Tower
from openline.structures.connections import (
    Attachment,
    BoltGroup,
    Brace,
    Connection,
    Hole,
    Incidence,
    Inventory,
    Restraint,
)
from openline.structures.geometry import Point
from openline.structures.members import Behavior
from openline.structures.panels import Body
from openline.structures.schedule import AxialCapacity, Bolt, Component, Cylinder, Piece, Schedule
from openline.structures.sections import EqualAngle, Rectangle
from openline.structures.supports import Hold, Support, Wire


def test_asce10_leg_example() -> None:
    # ASCE/SEI 10-15 commentary, Example 2, single-bolt strut. Effective
    # slenderness from (3.7-7) at L/r = 119 and (3.7-8) at L/r = 200.
    for ratio, expected in ((60 + 119 / 2, 19.8), (200, 7.2)):
        force = asce10.compression(
            u.in2(0.53), modulus=u.ksi(29000), yield_strength=u.ksi(36), slenderness=ratio
        )
        assert force.to(u.klbf) / 0.53 == pytest.approx(expected, abs=0.05)


def test_net_section_and_rupture() -> None:
    for one, expected in ((True, 225), (False, 250)):
        assert asce10.tension(u.mm2(1000), yield_strength=u.mpa(250), one_leg=one).to(
            u.kn
        ) == pytest.approx(expected)
    assert asce10.block_shear(
        shear=u.mm2(1000),
        tension=u.mm2(400),
        yield_strength=u.mpa(250),
        ultimate_strength=u.mpa(400),
    ).to(u.kn) == pytest.approx(340)
    with pytest.raises(ValueError, match="positive"):
        asce10.tension(u.mm2(-1), yield_strength=u.mpa(250), one_leg=True)


def test_angle_and_hole_rules() -> None:
    assert asce10.angle_slenderness(119, eccentric_ends=2, restrained_ends=0) == 119.5
    assert asce10.angle_slenderness(200, eccentric_ends=2, restrained_ends=0) == 200
    assert asce10.angle_slenderness(250, eccentric_ends=0, restrained_ends=2) == pytest.approx(
        199.95
    )
    with pytest.raises(ValueError, match="range"):
        asce10.angle_slenderness(251, eccentric_ends=0, restrained_ends=2)
    fy = u.mpa(250)
    modulus = u.gpa(200)
    limit = 80 * 2.62 / math.sqrt(250)
    for ratio, expected in (
        (10, 250),
        (1.5 * limit, 250 * (1.677 - 1.5 * 0.677)),
        (25, 0.0332 * math.pi**2 * 200000 / 25**2),
    ):
        assert asce10.angle_stress(ratio, yield_strength=fy, modulus=modulus).to(
            u.mpa
        ) == pytest.approx(expected)
    with pytest.raises(ValueError, match="width"):
        asce10.angle_stress(26, yield_strength=fy, modulus=modulus)
    area = asce10.net_area(
        u.mm2(2000),
        thickness=u.mm(10),
        holes=(u.mm(20), u.mm(20)),
        punched=True,
        stagger=((u.mm(40), u.mm(50)),),
    )
    assert area.to(u.mm2) == pytest.approx(2000 - 10 * (43.2 - 8))
    assert asce10.bolt_interaction(
        shear=u.kn(60), shear_limit=u.kn(100), tension=u.kn(40), tension_limit=u.kn(50)
    ) == pytest.approx(1.0)
    assert asce10.bearing(u.mm(20), thickness=u.mm(10), plate=u.mpa(400), bolt=u.mpa(800)).to(
        u.kn
    ) == pytest.approx(120)


class _Grade(StructuralSteel):
    modulus = u.gpa(200)
    yield_strength = u.mpa(250)
    ultimate_strength = u.mpa(450)


def _point(x: float, y: float = 0, z: float = 0) -> Point:
    return Point(u.m(x), u.m(y), u.m(z))


_SQUARE = Rectangle(u.mm(50), u.mm(50))


def _frame(
    *,
    fixed: bool = False,
    section: Rectangle | EqualAngle = _SQUARE,
    grade: type[StructuralSteel] = _Grade,
) -> Tower[Ground]:
    piece = Piece.straight(
        _point(0),
        _point(5),
        mark="P",
        role="brace",
        section=section,
        behavior=Behavior.FLEXURAL,
        capacity=AxialCapacity(tension=u.kn(10)),
    )
    schedule = Schedule(group="Test", material=grade, density=grade.density, pieces=(piece,))
    left = Restraint(
        across=True,
        along=True,
        up=True,
        rotation_across=fixed,
        rotation_along=fixed,
        rotation_up=fixed,
    )
    attach = Attachment.RIGID if fixed else Attachment.PINNED
    a = Connection(
        mark="A",
        name="West",
        point=piece.start,
        restraint=left,
        members=(Incidence("P", "start", attachment=attach),),
    )
    b = Connection(
        mark="B",
        name="East",
        point=piece.end,
        restraint=None if fixed else Restraint(along=True, up=True),
        members=(Incidence("P", "end", attachment=attach),),
    )
    return Tower(
        name="Specimen",
        datum=Ground((u.m(0),)),
        supports=(),
        voltages=(),
        line_angles=(),
        bases=(),
        legs=(),
        body=(Body(construction=schedule),),
        crossarms=(),
        peaks=(),
        head=(),
        inventory=Inventory(connections=(a, b)),
    )


def _pull(force: float) -> mech.LoadCase:
    return mech.LoadCase(name="End", loads=(mech.Load(joint="B", across=u.kn(force)),))


def test_case_status_and_missing_results() -> None:
    tower = _frame()
    result = mech.analyze(tower, _pull(20))
    solved = CaseResult(case=result.case, status="solved", response=result)
    failed = CaseResult(
        case=replace(_pull(30), name="Lost"), status="failed", reason="No equilibrium"
    )
    missing = CaseResult(
        case=replace(_pull(40), name="Unknown"), status="incomplete", reason="No load"
    )
    study = Study(
        structure=tower,
        order=result.order,
        divisions=result.divisions,
        steps=1,
        cases=(solved, failed, missing),
    )
    checked = axial.check(study)
    assert checked.status is Status.FAIL
    assert checked.member("P").utilization == 2
    assert {c.case for c in checked.member("P").missing} == {"Lost", "Unknown"}
    no_result = axial.check(replace(study, cases=(failed, missing)))
    assert no_result.status is Status.MISSING
    assert no_result.governing is None
    assert not no_result.failed
    assert no_result.member("P").status is Status.MISSING
    assert no_result.connection("A").status is Status.MISSING
    with pytest.raises(KeyError):
        no_result.member("Unknown")
    idle = mech.analyze(tower, _pull(0))
    assert axial.check(idle).status is Status.PASS
    assert axial.check(idle).utilization == 0


def test_tension_interaction_between_bending_and_axial_extrema() -> None:
    tower = _frame()
    line = mech.Distributed(member="P", across=u.n_per_m(2000), up=u.n_per_m(-1000))
    loads = (*_pull(50).loads, line)
    case = mech.LoadCase(name="Combined", loads=loads)
    study = mech.study(tower, (case, _pull(200)))
    bend = asce10.Bending(moments=(u.n_m(5000), u.n_m(5000)))
    detail = asce10.Member(mark="P", net=u.mm2(1000), bending=bend, shear=u.kn(20))
    checked = asce10.check(study, basis=asce10.Basis(members=(detail,)))
    assert checked.status is Status.MISSING
    assert checked.member("P").status is Status.PASS
    assert checked.connection("B").status is Status.MISSING
    interaction = next(c for c in checked.checks if c.rule == "Tension and bending")
    x = 2.5 - 2000 * 5000 / (250000 * 1000)
    assert interaction.station is not None
    assert interaction.station.si == pytest.approx(x)
    assert interaction.forces is not None
    assert interaction.forces.axial.si == pytest.approx(50000 + 2000 * (5 - x))
    assert abs(interaction.forces.moment_z.si) == pytest.approx(500 * x * (5 - x))
    ratio = (50000 + 2000 * (5 - x)) / 250000 + 500 * x * (5 - x) / 5000
    assert interaction.utilization == pytest.approx(ratio)
    worst = checked.member("P").governing
    assert worst
    assert worst.case == "Combined"
    assert worst.utilization == pytest.approx(ratio)
    assert checked.connection("A").missing[0].load is not None


def test_compression_and_bending_on_one_panel() -> None:
    frame = _frame()
    line = mech.Distributed(member="P", up=u.n_per_m(-1000))
    response = mech.analyze(frame, mech.LoadCase(name="Panel", loads=(*_pull(-20).loads, line)))
    bend = asce10.Bending(
        moments=(u.n_m(5000), u.n_m(5000)), lengths=(u.m(2), u.m(2)), cm=(1.0, 1.0)
    )
    detail = asce10.Member(mark="P", role="brace", slenderness=100, bending=bend, shear=u.kn(10))
    basis = asce10.Basis(members=(detail,))
    checked = asce10.check(response, basis=basis)
    rows = {c.clause: c for c in checked.member("P").checks}
    euler = math.pi**2 * 200e9 * 0.05**4 / 12 / 4
    pa = 0.05**2 * 250e6 * (1 - 100**2 * 250e6 / (4 * math.pi**2 * 200e9))
    assert rows["3.12-1"].utilization == pytest.approx(
        20000 / pa + 3125 / 5000 / (1 - 20000 / euler)
    )
    assert rows["3.12-1"].station is None
    assert rows["3.12-1"].forces is None
    assert rows["3.12-2"].utilization == pytest.approx(20000 / (0.05**2 * 250e6))
    assert (
        asce10.check(replace(response, order=2), basis=basis).member("P").status is Status.MISSING
    )
    unstable = replace(detail, bending=replace(bend, lengths=(u.m(10), u.m(10))))
    stability = asce10.check(response, basis=asce10.Basis(members=(unstable,))).member("P")
    assert stability.failed
    assert stability.missing
    assert stability.status is Status.FAIL


def test_angle_geometry_and_partial_coverage() -> None:
    tower = _frame(section=EqualAngle(u.mm(100), u.mm(10)))
    result = mech.analyze(tower, _pull(-30))
    rule = asce10.Member(mark="P", flat_width=u.mm(90), role="leg", slenderness=151)
    checked = asce10.check(result, basis=asce10.Basis(members=(rule,)))
    assert checked.member("P").status is Status.FAIL
    assert checked.member("P").failed[0].rule == "Slenderness"
    with pytest.raises(ValueError, match="width"):
        asce10.check(result, basis=asce10.Basis(members=(replace(rule, flat_width=u.mm(92)),)))
    with pytest.raises(ValueError, match="duplicate"):
        asce10.check(result, basis=asce10.Basis(members=(rule, rule)))
    result = mech.analyze(_frame(grade=StructuralSteel), _pull(1))
    group = asce10.check(result, basis=asce10.Basis()).member("P")
    assert group.status is Status.MISSING
    assert any(c.rule == "Yield strength" for c in group.missing)


def test_bolt_forces_follow_the_drilling_and_member_transfer() -> None:
    tower = _frame(fixed=True)
    a, b = tower.connections
    marks = ("F1", "F2")
    xs = (4.85, 4.95)
    bolts = tuple(
        Component(
            mark=mark,
            group="Bolts",
            name="M20",
            material=_Grade,
            shapes=(
                Bolt(
                    start=_point(x, z=-0.025),
                    end=_point(x, z=0.035),
                    diameter=u.mm(20),
                    pitch=u.mm(2.5),
                ),
            ),
        )
        for mark, x in zip(marks, xs, strict=True)
    )
    plate = Component(
        mark="Plate",
        group="Gussets",
        name="End",
        material=_Grade,
        shapes=(Cylinder(start=_point(4.9, z=0.025), end=_point(4.9, z=0.035), radius=u.mm(100)),),
    )
    holes = tuple(
        Hole(
            start=_point(x, z=-0.025),
            end=_point(x, z=0.025),
            diameter=u.mm(22),
            part="P",
            bolt=mark,
        )
        for mark, x in zip(marks, xs, strict=True)
    )
    group = BoltGroup(bolts=marks, members=("P",), parts=("Plate",))
    b = replace(b, holes=holes, parts=("Plate",), bolt_groups=(group,))
    tower = replace(tower, inventory=Inventory(components=(*bolts, plate), connections=(a, b)))
    # Translate the applied moments to the centroid at x = 4.9 m. The couple
    # along the line cancels the eccentricity of the upward force.
    load = mech.Load(
        joint="B", across=u.kn(20), up=u.kn(10), moment_along=u.kn_m(1), moment_up=u.kn_m(1)
    )
    response = mech.analyze(tower, mech.LoadCase(name="Bracket", loads=(load,)))
    design = asce10.Fastener(shear=u.kn(20), proof=u.mpa(400), prying=u.kn(1))
    detail = asce10.Connection(
        member="P",
        joint="B",
        opening="forward",
        end=u.mm(40),
        edge=u.mm(30),
        finish="rolled",
    )
    checks = asce10.check(
        response,
        basis=asce10.Basis(
            connections=asce10.Joints(fastener=design, shear=u.mpa(120), details=(detail,))
        ),
    ).connection("B")
    shear = [c for c in checks.checks if c.rule == "Bolt shear"]
    assert len(shear) == 2
    assert [c.utilization for c in shear] == pytest.approx([math.sqrt(2) / 2] * 2)
    interaction = [c for c in checks.checks if c.clause == "4.3-2"]
    tension = 400 * math.pi / 4 * (20 - 0.974 * 2.5) ** 2
    assert [c.utilization for c in interaction] == pytest.approx(
        [math.sqrt(0.5 + (6000 / tension) ** 2)] * 2
    )
    assert {c.rule for c in checks.missing} == {"Mating part"}
    assert {dict(c.inputs)["Bolt"] for c in shear} == set(marks)
    unresolved = asce10.Joints(details=(detail,), fastener=replace(design, prying=None))
    partial = asce10.check(response, basis=asce10.Basis(connections=unresolved))
    assert "Bolt tension" in {c.rule for c in partial.connection("B").missing}
    # A complete attachment envelope replaces the individual bolt checks.
    limit = asce10.TransferLimit(joint="B", member="P", force=u.kn(50), moment=u.kn_m(10))
    result = asce10.check(response, basis=asce10.Basis(connections=asce10.Joints(details=(limit,))))
    connection = result.connection("B")
    # The undrilled mating plate is still a geometric conflict on both shanks.
    assert [row.rule for row in connection.failed] == ["Undrilled intersection"] * 2
    (envelope,) = (
        row for row in connection.checks if row.clause == "Specified attachment envelope"
    )
    assert len(connection.checks) == 3
    assert envelope.status is Status.PASS


def test_foundation_transport_weight_and_contact() -> None:
    frame = _frame(fixed=True)
    load = mech.Load(joint="B", across=u.kn(2), up=u.kn(-3))
    response = mech.analyze(frame, mech.LoadCase(name="Foot", loads=(load,)))
    contact = foundations.Contact(across=u.m(2), along=u.m(3), pressure=u.kpa(40))
    foot = foundations.Footing(
        joint="A",
        point=_point(0, z=-2),
        weight=u.kn(100),
        sliding=u.kn(10),
        overturning=u.kn_m(25),
        contact=contact,
    )
    checks = foundations.check(response, basis=(foot,)).foundation("A")
    assert checks.status is Status.PASS
    rows = {c.rule: c for c in checks.checks}
    assert rows["Sliding"].utilization == pytest.approx(0.2)
    assert rows["Overturning"].utilization == pytest.approx(19 / 25)
    assert rows["Bearing pressure"].utilization == pytest.approx((103 + 3 * 19) / 6 / 40)
    moved = rows["Bearing pressure"].load
    assert moved is not None
    assert moved.up.to(u.kn) == pytest.approx(-103)
    assert moved.moment_along.to(u.kn_m) == pytest.approx(19)
    partial = foundations.check(response, basis=(replace(foot, weight=None),))
    assert partial.status is Status.MISSING
    assert partial.missing[0].rule == "Bearing pressure"
    assert partial.missing[0].demand is None
    with pytest.raises(ValueError, match="unknown"):
        foundations.check(response, basis=(replace(foot, joint="B"),))


def test_service_movements_and_hardware_coverage() -> None:
    support = Support(Wire.PHASE, _point(5), Hold.SUSPENSION, joints=("B",))
    frame = replace(_frame(fixed=True), supports=(support,))
    response = mech.analyze(frame, _pull(20))
    relative = serviceability.Joint(mark="B", relative_to="A", horizontal=u.mm(0.1))
    hardware = serviceability.Hardware(support=support, swing=u.degrees(12), tension=u.kn(30))
    checks = serviceability.check(response, joints=(relative,), hardware=(hardware,))
    assert checks.status is Status.FAIL
    assert checks.joint("B").utilization == pytest.approx(2.0)
    assert checks.support(support).status is Status.MISSING
    state = SupportResult(
        support=support,
        position=_point(5),
        installed=_point(5),
        mounts=(_point(5, z=3),),
        swing=u.degrees(6),
        tensions=(u.kn(25),),
        reactions=(),
        pins=(),
        pulls=(),
    )
    resolved = serviceability.check(replace(response, supports=(state,)), hardware=(hardware,))
    assert resolved.support(support).status is Status.PASS
    assert resolved.governing is not None
    assert resolved.governing.utilization == pytest.approx(25 / 30)
    with pytest.raises(ValueError, match="different heights"):
        serviceability.check(response, joints=(replace(relative, drift=0.002),))


def test_published_bearing_series() -> None:
    # ASCE/SEI 10-15 Table C4-1. The first three A36 thicknesses govern
    # in bearing for the listed 3/4-in fastener.
    for thickness, kips in ((0.125, 8.16), (0.1875, 12.23), (0.25, 16.31)):
        force = asce10.bearing(
            u.inch(0.75), thickness=u.inch(thickness), plate=u.ksi(58), bolt=u.ksi(60)
        )
        assert force.to(u.klbf) == pytest.approx(kips, abs=0.005)


def test_shear_on_both_legs_of_an_angle() -> None:
    section = EqualAngle(u.mm(100), u.mm(10))
    frame = _frame(fixed=True, section=section)
    load = mech.Load(joint="B", up=u.kn(-2), along=u.kn(1))
    response = mech.analyze(frame, mech.LoadCase(name="Angle", loads=(load,)))
    plane = asce10.AngleShear(leg="y", offset=u.mm(10))
    member = asce10.Member(mark="P", flat_width=u.mm(90), shear=plane, bending=asce10.Bending())
    group = asce10.check(response, basis=asce10.Basis(members=(member,))).member("P")
    rows = {c.clause: c for c in group.checks}
    torque = 1000 * 10 * 10 / (190 * 10**3 / 3)
    assert rows["3.15-4"].utilization == pytest.approx((1.5 * 2000 / (95 * 10) + torque) / 145)
    assert rows["3.15-5"].utilization == pytest.approx((1.5 * 1000 / (95 * 10) + torque) / 145)
    assert rows["3.14"].forces is not None


def test_drawn_tie_slenderness_bounds() -> None:
    frame = _frame()
    schedule = frame.schedules[0]
    piece = replace(frame.pieces["P"], behavior=Behavior.TENSION_ONLY)
    tie = replace(frame, body=(Body(construction=replace(schedule, pieces=(piece,))),))
    response = mech.analyze(tie, _pull(2))
    for ratio, status in (
        (300, Status.FAIL),
        (301, Status.PASS),
        (500, Status.PASS),
        (501, Status.FAIL),
    ):
        design = asce10.Member(mark="P", role="draw", slenderness=ratio, net=piece.section.area)
        checked = asce10.check(response, basis=asce10.Basis(members=(design,)))
        assert checked.member("P").status is status


def test_attachment_limit_uses_both_signed_resultants_at_one_datum() -> None:
    frame = _frame(fixed=True)
    load = mech.Load(joint="B", across=u.kn(3), up=u.kn(-4), moment_along=u.kn_m(-12))
    response = mech.analyze(frame, mech.LoadCase(name="Joint", loads=(load,)))
    end = asce10.TransferLimit(joint="B", member="P", force=u.kn(10), moment=u.kn_m(20))
    basis = asce10.Basis(connections=asce10.Joints(details=(end,)))
    checked = asce10.check(response, basis=basis)
    (row,) = checked.connection("B").checks
    assert row.load is not None
    assert row.load.moment_along.si == pytest.approx(-12000)
    assert row.utilization == pytest.approx(1.1)
    sleeve = replace(end, points=(_point(4), _point(6)))
    checked_sleeve = asce10.check(
        response, basis=replace(basis, connections=asce10.Joints(details=(sleeve,)))
    )
    (face,) = checked_sleeve.connection("B").checks
    assert face.load == row.load
    assert face.utilization == pytest.approx(5 / 10 + 16 / 20)
    for name, expected in (("Datum moment", 12), ("Point 1 moment", 8), ("Point 2 moment", 16)):
        value = dict(face.inputs)[name]
        assert isinstance(value, u.Moment)
        assert value.to(u.kn_m) == pytest.approx(expected)
    assert row.status == Status.FAIL
    assert checked.connection("A").missing
    with pytest.raises(ValueError, match="positive"):
        replace(end, moment=u.kn_m(0))
    with pytest.raises(ValueError, match="duplicate selection"):
        asce10.check(
            response,
            basis=replace(
                basis,
                connections=asce10.Joints(details=(end, asce10.Connection(joint="B", member="P"))),
            ),
        )


def test_panel_end_moments_include_physical_bracing_only() -> None:
    frame = _frame()
    mid = Connection(
        mark="J",
        name="Brace",
        point=_point(2.5),
        members=(
            Incidence(
                "P",
                "through",
                attachment=Attachment.PINNED,
                brace=Brace(major=u.kn_per_m(5), minor=u.kn_per_m(5), force=u.kn(1)),
            ),
        ),
    )
    frame = replace(frame, inventory=Inventory(connections=(*frame.connections, mid)))
    load = mech.LoadCase(name="Panels", loads=(*_pull(-1).loads, mech.Load(joint="J", up=u.kn(-1))))
    result = mech.analyze(frame, load, divisions=2)
    b = asce10.Member(
        mark="P", effective=(1.0, 1.0), role="brace", bending=asce10.Bending(cm=(1.0, 1.0))
    )
    checks = asce10.check(result, basis=asce10.Basis(members=(b,))).checks
    ends = [dict(c.inputs) for c in checks if c.clause == "3.12-2"]
    assert len(ends) == 2
    assert [d["Panel start"] for d in ends] == [u.m(0), u.m(2.5)]
    assert all(d["Minor KL"] == u.m(2.5) for d in ends)
    assert any(c.rule == "Minor brace stiffness" and c.status == "fail" for c in checks)
    with pytest.raises(ValueError, match="K factors"):
        replace(b, slenderness=100.0)
