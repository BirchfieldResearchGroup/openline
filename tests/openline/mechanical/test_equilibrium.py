"""Closed-form checks through the same schedule and joint API as catalog towers."""

import math
from dataclasses import replace
from typing import Literal

import pytest

from openline import drawing
from openline import mechanical as mech
from openline import units as u
from openline.limits import axial
from openline.materials import StructuralSteel
from openline.records import Missing
from openline.structures import Ground, Tower
from openline.structures.connections import (
    Attachment,
    Connection,
    Incidence,
    Inventory,
    Release,
    Restraint,
)
from openline.structures.foundations import Springs
from openline.structures.geometry import Point
from openline.structures.members import Behavior
from openline.structures.panels import Body
from openline.structures.schedule import AxialCapacity, Piece, Prism, Schedule
from openline.structures.sections import Circle, EqualAngle, Pipe, Rectangle


class Steel(StructuralSteel):
    modulus = u.gpa(200)


def point(x: float, y: float = 0, z: float = 0) -> Point:
    return Point(u.m(x), u.m(y), u.m(z))


def tower(pieces: tuple[Piece, ...], *joints: Connection) -> Tower[Ground]:
    schedule = Schedule(group="Test", pieces=pieces, material=Steel, density=Steel.density)
    return Tower(
        name="Test",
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
        inventory=Inventory(connections=joints),
    )


FIXED = Restraint(
    across=True, along=True, up=True, rotation_across=True, rotation_along=True, rotation_up=True
)
PIN = Restraint(across=True, along=True, up=True)
GUIDE = Restraint(along=True, up=True)
RECT = Rectangle(u.mm(20), u.mm(50))
EI = Steel.modulus.si * RECT.inertia.z.si
ZERO = u.degrees(0)


def beam(
    *,
    behavior: Behavior = Behavior.FLEXURAL,
    left: Restraint = FIXED,
    right: Restraint | None = None,
    start: Attachment | Release = Attachment.RIGID,
    end: Attachment = Attachment.RIGID,
    springs: Springs | None = None,
    through: int = 0,
    rotation: u.Angle = ZERO,
    section: Rectangle | EqualAngle | Circle = RECT,
    offset: float = 0.0,
) -> Tower[Ground]:
    p = Piece.straight(
        point(0),
        point(5),
        mark="P",
        role="chord",
        section=section,
        behavior=behavior,
        rotation=rotation,
        capacity=AxialCapacity(tension=u.kn(75)),
    )

    def joint(
        mark: str,
        x: float,
        at: Literal["start", "through", "end"],
        attachment: Attachment | Release,
        restraint: Restraint | None = None,
    ) -> Connection:
        return Connection(
            mark=mark,
            name="bearing",
            point=point(x, offset if at == "end" else 0),
            members=(Incidence("P", at, attachment=attachment, rigid_offset=bool(offset)),),
            restraint=restraint,
            springs=springs if at == "end" else None,
        )

    return tower(
        (p,),
        joint("A", 0, "start", start, left),
        *(
            joint(f"J{i}", 5 * i / (through + 1), "through", Attachment.PINNED)
            for i in range(1, through + 1)
        ),
        joint("B", 5, "end", end, right),
    )


def bar(behavior: Behavior = Behavior.AXIAL, *, fixed: bool = False) -> Tower[Ground]:
    return beam(
        behavior=behavior,
        left=PIN,
        right=PIN if fixed else GUIDE,
        start=Attachment.PINNED,
        end=Attachment.PINNED,
    )


def test_axial_bar_and_factored_actions() -> None:
    t = bar()
    case = mech.LoadCase(name="Pull", loads=(mech.Load(joint="B", across=u.kn(100)),))
    r = mech.analyze(t, case)
    assert r.displacement("B").across.si == pytest.approx(0.0025)
    assert r.reaction("A").across.si == pytest.approx(-1e5)
    assert r.member("P").axial.si == pytest.approx(1e5)
    assert r.connection("A").transfers[0].axial.si == pytest.approx(1e5)
    alt = mech.analyze(t, mech.Combination(name="Push", cases=((-0.5, case),)))
    limits = mech.envelope((r, alt))
    assert limits.member("P").axial.minimum.value.si == pytest.approx(-50000)
    assert limits.reaction("A").across.minimum.case == "Pull"
    assert limits.reaction("A").across.maximum.case == "Push"
    checks = axial.check(r)
    assert checks.governing is not None
    assert checks.governing.utilization == pytest.approx(100 / 75)
    assert len(checks.missing) == 2
    assert len(axial.check(alt).missing) == 3
    assert drawing.scene(t).deformed(r, scale=10).colored(checks).glb()[:4] == b"glTF"
    for sheet in (
        drawing.axial(r),
        drawing.deformed(r),
        drawing.moment(r),
        drawing.reactions(r),
        drawing.utilization(checks),
    ):
        assert "<svg" in sheet.svg()


def test_strain_settlement_and_one_sided_members() -> None:
    pull = mech.LoadCase(name="Preload", loads=(mech.Pretension(member="P", force=u.kn(5)),))
    held = mech.analyze(bar(Behavior.TENSION_ONLY, fixed=True), pull, order=2, steps=4)
    assert held.member("P").axial.to(u.kn) == pytest.approx(5.0)
    free = mech.analyze(bar(), pull)
    assert free.member("P").axial.si == pytest.approx(0, abs=1e-9)
    assert free.displacement("B").across.si == pytest.approx(-5000 * 5 / (200e9 * 0.001))
    heat = mech.LoadCase(
        name="Heating",
        loads=(mech.TemperatureChange(member="P", initial=u.celsius(10), final=u.celsius(40)),),
    )
    force = 200e9 * 0.001 * 12e-6 * 30
    assert mech.analyze(bar(fixed=True), heat).member("P").axial.si == pytest.approx(-force)
    assert mech.analyze(bar(), heat).displacement("B").across.si == pytest.approx(5 * 30 * 12e-6)
    assert mech.analyze(bar(Behavior.TENSION_ONLY, fixed=True), heat).member("P").axial.si == 0
    imposed = mech.LoadCase(name="Stretch", loads=(mech.Movement(joint="B", across=u.mm(1)),))
    assert mech.analyze(bar(fixed=True), imposed).member("P").axial.si == pytest.approx(40000)
    assert (
        mech.analyze(bar(Behavior.COMPRESSION_ONLY, fixed=True), imposed).member("P").axial.si == 0
    )
    with pytest.raises(ValueError, match="restrained"):
        mech.analyze(bar(), imposed)
    with pytest.raises(mech.Instability):
        mech.analyze(
            bar(Behavior.TENSION_ONLY),
            mech.LoadCase(name="Push", loads=(mech.Load(joint="B", across=u.n(-1)),)),
        )


def test_tripod() -> None:
    top = point(0, 0, 4)
    feet = [point(3 * math.cos(i * math.tau / 3), 3 * math.sin(i * math.tau / 3)) for i in range(3)]
    pieces = tuple(
        Piece.straight(foot, top, mark=f"P{i}", role="chord", section=RECT, behavior=Behavior.AXIAL)
        for i, foot in enumerate(feet)
    )
    bases = tuple(
        Connection(
            mark=f"B{i}",
            name="foot",
            point=p.start,
            restraint=PIN,
            members=(Incidence(p.mark, "start", attachment=Attachment.PINNED),),
        )
        for i, p in enumerate(pieces)
    )
    apex = Connection(
        mark="A",
        name="apex",
        point=top,
        members=tuple(Incidence(p.mark, "end", attachment=Attachment.PINNED) for p in pieces),
    )
    t = tower(pieces, *bases, apex)
    case = mech.LoadCase(name="Test", loads=(mech.Load(joint="A", up=u.kn(-12)),))
    r = mech.analyze(t, case)
    for m in r.members:
        assert m.axial.si == pytest.approx(-5000)
    for reaction in r.reactions:
        assert reaction.up.si == pytest.approx(4000)
    assert r.displacement("A").up.si == pytest.approx(-5000 * 5 / (200e9 * 0.001 * 0.8))
    assert mech.readiness(t).ready


def test_portal_against_pynite() -> None:
    # Independent PyNiteFEA 3.3.0 FEModel3D.analyze_linear with a square
    # section, A=.01, Iy=Iz=.1**4/12, J=.140577014955*.1**4, E=200 GPa, nu=.3.
    points = dict(A=point(0), B=point(0, 0, 3), C=point(4, 0, 3), D=point(4))
    pieces = tuple(
        Piece.straight(
            points[a],
            points[b],
            mark=a + b,
            role="chord",
            section=Rectangle(u.m(0.1), u.m(0.1)),
            behavior=Behavior.FLEXURAL,
        )
        for a, b in zip("ABC", "BCD", strict=True)
    )
    joints = tuple(
        Connection(
            mark=mark,
            point=p,
            name="portal",
            restraint=FIXED if mark in "AD" else None,
            members=tuple(
                Incidence(
                    member.mark,
                    "start" if p == member.start else "end",
                    attachment=Attachment.RIGID,
                )
                for member in pieces
                if p in (member.start, member.end)
            ),
        )
        for mark, p in points.items()
    )
    case = mech.LoadCase(
        name="Spatial",
        loads=(
            mech.Load(joint="B", across=u.n(1200), along=u.n(350), up=u.n(-5000)),
            mech.Load(
                joint="C",
                across=u.n(-400),
                up=u.n(-2300),
                moment_across=u.n_m(35),
                moment_along=u.n_m(42),
                moment_up=u.n_m(17),
            ),
        ),
    )
    r = mech.analyze(tower(pieces, *joints), case)
    for mark, expected in {
        "B": (
            8.44638037970e-4,
            1.37626258958e-3,
            -7.11865165029e-6,
            -6.39769426706e-4,
            1.95979268666e-4,
            -2.13255572846e-4,
        ),
        "C": (
            8.43053844096e-4,
            4.19237410422e-4,
            -3.83134834971e-6,
            -2.42230573294e-4,
            2.09148652711e-4,
            -1.99015179126e-4,
        ),
    }.items():
        d = r.displacement(mark)
        assert (
            d.across.si,
            d.along.si,
            d.up.si,
            d.rotation_across.si,
            d.rotation_along.si,
            d.rotation_up.si,
        ) == pytest.approx(expected, rel=1e-9)
    for mark, values in {
        "A": (
            -407.903062942,
            -308.598851496,
            4745.767766858,
            818.325736525,
            -720.731965894,
            76.868799624,
        ),
        "D": (
            -392.096937058,
            -41.401148504,
            2554.232233142,
            196.674263475,
            -704.339101538,
            71.735794391,
        ),
    }.items():
        f = r.reaction(mark)
        assert (
            f.across.si,
            f.along.si,
            f.up.si,
            f.moment_across.si,
            f.moment_along.si,
            f.moment_up.si,
        ) == pytest.approx(values, rel=1e-9)


@pytest.mark.parametrize("section", [Circle(u.mm(60)), Pipe(u.mm(60), u.mm(3))])
def test_round_sections(section: Circle) -> None:
    t = beam(section=section)
    assert mech.takeoff(t).volume.si == pytest.approx(5 * section.area.si)
    r = mech.analyze(
        t, mech.LoadCase(name="Torque", loads=(mech.Load(joint="B", moment_across=u.n_m(10)),))
    )
    assert r.displacement("B").rotation_across.si == pytest.approx(
        50 / (Steel.shear_modulus().si * section.torsion.si)
    )
    assert drawing.scene(t).glb()[:4] == b"glTF"
    assert "<svg" in drawing.isometric(t).svg()


def test_cantilever_bending_rotation_and_torsion() -> None:
    case = mech.LoadCase(
        name="Tip", loads=(mech.Load(joint="B", up=u.n(-10), moment_across=u.n_m(25)),)
    )
    r = mech.analyze(beam(), case)
    assert r.displacement("B").up.si == pytest.approx(-10 * 5**3 / (3 * EI))
    assert r.displacement("B").rotation_along.si == pytest.approx(10 * 5**2 / (2 * EI))
    assert r.displacement("B").rotation_across.si == pytest.approx(
        25 * 5 / (Steel.shear_modulus().si * RECT.torsion.si)
    )
    assert r.reaction("A").moment_along.si == pytest.approx(-50)
    assert r.member("P").at(u.m(2)).moment_z.si == pytest.approx(30)
    assert r.member("P").at(u.m(0)).torsion.si == pytest.approx(25)
    rotated = mech.analyze(beam(rotation=u.degrees(90)), case)
    assert rotated.displacement("B").up.si == pytest.approx(
        -10 * 5**3 / (3 * 200e9 * RECT.inertia.y.si)
    )


def test_unsymmetric_angle_couples_bending_about_both_axes() -> None:
    angle = EqualAngle(u.mm(100), u.mm(10))
    case = mech.LoadCase(name="Tip", loads=(mech.Load(joint="B", up=u.n(-10)),))
    t = beam(section=angle)
    movement = mech.analyze(t, case).displacement("B")
    i = angle.inertia
    determinant = i.y.si * i.z.si - i.yz.si**2
    common = 10 * 5**3 / (3 * Steel.modulus.si * determinant)
    assert movement.up.si == pytest.approx(-common * i.y.si)
    assert movement.along.si == pytest.approx(-common * i.yz.si)
    # A physical reflection through the x-z plane reverses the coupling.
    p = t.pieces["P"]

    def reflect(q: Point) -> Point:
        return Point(q.across, -q.along, q.height)

    assert isinstance(p.solid, Prism)
    shape = Prism(tuple(map(reflect, p.solid.first)), tuple(map(reflect, p.solid.last)))
    mirrored = tower((replace(p, solid=shape),), *t.connections)
    other = mech.analyze(mirrored, case).displacement("B")
    assert other.up.si == pytest.approx(movement.up.si)
    assert other.along.si == pytest.approx(-movement.along.si)


def test_uniform_load_pins_and_through_member() -> None:
    t = beam(left=PIN, right=GUIDE, start=Attachment.PINNED, end=Attachment.PINNED, through=1)
    w = 12
    case = mech.LoadCase(name="UDL", loads=(mech.Distributed(member="P", up=u.n_per_m(-w)),))
    r = mech.analyze(t, case)
    assert r.reaction("A").up.si == pytest.approx(w * 5 / 2)
    assert r.displacement("J1").up.si == pytest.approx(-5 * w * 5**4 / (384 * EI))
    assert abs(r.member("P").at(u.m(0)).moment_z.si) < 1e-10
    assert abs(r.member("P").at(u.m(2.5)).moment_z.si) == pytest.approx(w * 25 / 8)
    assert abs(r.member("P").at(u.m(1)).moment_z.si) == pytest.approx(w * 4 / 2)
    assert r.connection("J1").transfers[0].load.up.si == pytest.approx(0, abs=1e-10)
    r = mech.analyze(t, mech.LoadCase(name="Point", loads=(mech.Load(joint="J1", up=u.n(-20)),)))
    m = r.member("P")
    # For this member +y points down. The left cut balances the upward reaction.
    assert m.at(u.m(2.5), side="before").shear_y.si == pytest.approx(10)
    assert m.at(u.m(2.5)).shear_y.si == pytest.approx(-10)
    assert r.connection("J1").transfers[0].load.up.si == pytest.approx(-20)
    assert r.displacement("J1").up.si == pytest.approx(-20 * 125 / (48 * EI))
    fixed = mech.analyze(beam(right=FIXED), case)
    assert abs(fixed.reaction("A").moment_along.si) == pytest.approx(w * 25 / 12)
    simple = beam(left=PIN, right=GUIDE, start=Attachment.PINNED, end=Attachment.PINNED)
    span = mech.analyze(simple, case).member("P").segments[0]
    assert abs(span.peak("z").si) == pytest.approx(w * 25 / 8)


def test_joint_springs_and_eccentricity() -> None:
    wind = mech.Wind(
        speed=u.m_per_s(20), direction=u.degrees(0), density=u.kg_per_m3(1.2), drag=1.5
    )
    loaded = mech.analyze(beam(), mech.LoadCase(name="Wind", loads=(wind,)))
    # Normal flow along Y sees the 20 mm width along Z.
    assert loaded.reaction("A").along.si == pytest.approx(-240 * 1.5 * 0.02 * 5)
    case = mech.LoadCase(name="Tip", loads=(mech.Load(joint="B", up=u.n(-10)),))
    r = mech.analyze(beam(offset=0.1), case)
    assert r.reaction("A").moment_across.si == pytest.approx(1)
    r = mech.analyze(beam(springs=Springs(up=u.n_per_m(3000))), case)
    assert r.displacement("B").up.si == pytest.approx(-10 / (3000 + 3 * EI / 125))
    assert sum(x.up.si for x in r.reactions) == pytest.approx(10)
    r = mech.analyze(beam(start=Release(z=u.n_m_per_rad(1e4))), case)
    assert r.displacement("B").up.si == pytest.approx(-10 * (125 / (3 * EI) + 25 / 1e4))
    eccentric = beam(offset=0.1)
    a, b = eccentric.connections
    b = replace(b, members=(replace(b.members[0], rigid_offset=False),))
    with pytest.raises(Missing, match="offset"):
        mech.analyze(replace(eccentric, inventory=Inventory(connections=(a, b))), case)


def test_readiness_reports_eccentric_joints_even_without_supports() -> None:
    t = beam(offset=0.1)
    a, b = t.connections
    a = replace(a, restraint=None)
    b = replace(b, members=(replace(b.members[0], rigid_offset=False),))
    report = mech.readiness(replace(t, inventory=Inventory(connections=(a, b))))
    assert any("foundation" in issue.reason for issue in report.issues)
    offset = next(issue for issue in report.issues if issue.offset is not None)
    assert (offset.mark, offset.joint, offset.at, offset.offset) == ("P", "B", "end", u.mm(100))


def test_euler_column_and_free_vibration_converge() -> None:
    t = beam(left=PIN, right=GUIDE, start=Attachment.PINNED, end=Attachment.PINNED, through=1)
    case = mech.LoadCase(name="Compression", loads=(mech.Load(joint="B", across=u.n(-100)),))
    coarse = mech.buckling(mech.analyze(t, case), count=1).factors[0]
    r = mech.analyze(t, case, divisions=6)
    assert len(r.connections) == 3
    factor = mech.buckling(r, count=1).factors[0]
    assert coarse > factor
    assert factor == pytest.approx(math.pi**2 * EI / (25 * 100), rel=1e-5)
    first = mech.modes(t, count=1, divisions=6)[0].frequency
    assert first is not None
    assert first.si == pytest.approx(math.pi / 50 * math.sqrt(EI / (7850 * 0.001)), rel=1e-5)
    bent = replace(case, loads=(*case.loads, mech.Load(joint="J1", up=u.n(-1))))
    second = mech.analyze(t, bent, order=2, divisions=6)
    assert second.displacement("J1").up < mech.analyze(t, bent).displacement("J1").up
    # Beam-column under a central transverse force with constant compressive end load.
    k = math.sqrt(100 / EI)
    exact = (math.tan(k * 2.5) - k * 2.5) / (2 * 100 * k)
    assert second.displacement("J1").up.si == pytest.approx(-exact, rel=1e-5)
    stepped = mech.analyze(t, bent, order=2, divisions=6, steps=8)
    assert stepped.displacement("J1").up.si == pytest.approx(-exact, rel=1e-5)
    assert len(stepped.iterations) == 8
    assert all(n >= 1 for n in stepped.iterations)
    assert stepped.force_error < u.n(1e-6)
    assert stepped.moment_error < u.n_m(1e-6)
    with pytest.raises(ValueError, match="steps"):
        mech.analyze(t, case, steps=0)
    with pytest.raises(mech.Instability):
        mech.analyze(
            t,
            mech.Combination(name="Unstable", cases=((factor * 1.1, case),)),
            order=2,
            divisions=6,
        )


def test_weight_source_is_unique_for_the_active_combination() -> None:
    g = mech.LoadCase(name="Steel", loads=(mech.SelfWeight(),))
    h = mech.LoadCase(name="Equipment", loads=(mech.SelfWeight(), mech.Load(joint="B", up=u.n(-1))))
    with pytest.raises(ValueError, match="self-weight"):
        mech.Combination(name="Duplicate", cases=((1.0, g), (1.0, h)))
    valid = mech.Combination(name="Factored", cases=((1.5, g), (0.0, h)))
    t = beam()
    assert mech.analyze(t, valid).reaction("A").up.si == pytest.approx(
        1.5 * mech.analyze(t, g).reaction("A").up.si
    )


def test_joint_moment_needs_a_rotational_path() -> None:
    case = mech.LoadCase(name="Torsion", loads=(mech.Load(joint="B", moment_across=u.n_m(1)),))
    report = mech.readiness(bar(), case)
    assert not report.ready
    assert "B has an applied couple" in report.issues[0].reason
    with pytest.raises(Missing, match="couple"):
        mech.analyze(bar(), case)
    assert mech.readiness(beam(), case).ready
    assert mech.analyze(beam(), case).reaction("A").moment_across.si == pytest.approx(-1)


def test_distributed_second_order_bending_needs_resolution() -> None:
    t = beam(right=FIXED)
    case = mech.LoadCase(name="Uniform", loads=(mech.Distributed(member="P", up=u.n_per_m(-12)),))
    assert mech.readiness(t, case).ready
    assert not mech.readiness(t, case, order=2).ready
    with pytest.raises(Missing, match="divisions"):
        mech.analyze(t, case, order=2)
    assert mech.readiness(t, case, order=2, divisions=2).ready

    def minimum(order: int, count: int) -> float:
        result = mech.analyze(t, case, order=order, divisions=count)
        return min(p.height.si for segment in result.curves for p in segment.points)

    linear = minimum(1, 1)
    assert linear == pytest.approx(-12 * 5**4 / (384 * EI))
    fine = minimum(2, 16)
    assert linear < fine < 0
    assert minimum(2, 8) == pytest.approx(fine, rel=1e-6)


def test_limits_keep_case_cut_and_simultaneous_components() -> None:
    t = beam(left=PIN, right=GUIDE, start=Attachment.PINNED, end=Attachment.PINNED)
    case = mech.LoadCase(name="Uniform", loads=(mech.Distributed(member="P", up=u.n_per_m(-12)),))
    r = mech.analyze(t, case)
    alt = mech.analyze(t, mech.Combination(name="Reverse", cases=((-0.5, case),)))
    envelope = mech.envelope((r, alt))
    bound = envelope.member("P").moment_z.minimum
    assert bound.station is not None
    assert bound.station.si == pytest.approx(2.5)
    assert bound.value.si == pytest.approx(-37.5)
    assert bound.case == "Uniform"
    assert bound.forces == envelope.response(bound.case).member("P").at(bound.station)
    assert envelope.member("P").moment_z.maximum.case == "Reverse"
    assert envelope.reaction("A").up.maximum.value.si == pytest.approx(30)
    assert envelope.displacement("A").rotation_along.maximum.value.si == pytest.approx(0)
    assert envelope.reaction("B").moment_up.minimum.value.si == pytest.approx(0)
    with pytest.raises(ValueError, match="analysis order"):
        mech.envelope((r, mech.analyze(t, alt.case, order=2, divisions=4)))


def test_limits_resolve_both_sides_of_a_point_action() -> None:
    t = beam(left=PIN, right=GUIDE, start=Attachment.PINNED, end=Attachment.PINNED, through=1)
    case = mech.LoadCase(
        name="Point & line",
        loads=(mech.Load(joint="J1", up=u.n(20)), mech.Distributed(member="P", up=u.n_per_m(-6))),
    )
    r = mech.analyze(t, case)
    env = mech.envelope((r,))
    shear = env.member("P").shear_y
    assert shear.minimum.station == shear.maximum.station == u.m(2.5)
    assert shear.minimum.side == "before"
    assert shear.maximum.side == "after"
    assert shear.maximum.value.si - shear.minimum.value.si == pytest.approx(20)
    assert "Station jump" in drawing.member(r, "P").svg()
    assert "Point &amp; line" in drawing.foundation(env, "A").svg()
    assert "Geometry only" in drawing.gaps(t).svg()
    load = mech.LoadCase(name="Compression", loads=(mech.Load(joint="B", across=u.n(-100)),))
    b = mech.buckling(mech.analyze(t, load, divisions=6), count=1)
    assert "Compression" in drawing.buckling(b).svg()
    with pytest.raises(ValueError, match="mode"):
        drawing.buckling(b, mode=0)


def test_shared_section_preserves_both_face_loads_and_moment_arms() -> None:
    base = beam(through=1)
    a, mid, b = base.connections
    through = Incidence(
        "P", "through", station=u.m(2.5), attachment=Attachment.RIGID, rigid_offset=True
    )
    front = replace(mid, members=(through,))
    back = replace(front, mark="K", point=point(2.5, 0.1))
    model = tower((base.pieces["P"],), a, front, back, b)
    case = mech.LoadCase(
        name="Two faces",
        loads=(
            mech.Load(joint="J1", up=u.n(-3)),
            mech.Load(joint="K", up=u.n(-7)),
        ),
    )
    r = mech.analyze(model, case)
    for mark, force in (("J1", -3), ("K", -7)):
        (transfer,) = r.connection(mark).transfers
        assert transfer.load.up.si == pytest.approx(force)
        assert transfer.load.moment_across.si == pytest.approx(0, abs=1e-9)
    reaction = r.reaction("A")
    assert reaction.up.si == pytest.approx(10)
    assert reaction.moment_across.si == pytest.approx(0.7)
    assert reaction.moment_along.si == pytest.approx(-25)
    left, right = r.displacement("J1"), r.displacement("K")
    assert (right.up - left.up).si == pytest.approx(0.1 * left.rotation_across.si)
    assert right.rotation_across == left.rotation_across
    with pytest.raises(Missing, match="rigid through"):
        mech.analyze(tower((base.pieces["P"],), a, mid, back, b), case)
