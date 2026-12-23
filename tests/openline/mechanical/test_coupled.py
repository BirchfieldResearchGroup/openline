"""Independent equilibrium checks for joint, wire, string and weather actions."""

import math
from dataclasses import replace

import numpy as np
import pytest

from openline import mechanical as m
from openline import units as u
from openline.catalog.conductors.astm.b232 import TERN
from openline.environment import Earth
from openline.hardware import InsulatorString, Mounting
from openline.limits import serviceability
from openline.lines import Circuit, Line, Strung
from openline.materials import StructuralSteel
from openline.mechanical._loading import resolve
from openline.records import Missing
from openline.structures import Ground, Tower
from openline.structures.connections import Attachment, Connection, Incidence, Inventory, Restraint
from openline.structures.geometry import Point
from openline.structures.members import Behavior
from openline.structures.panels import Body
from openline.structures.schedule import (
    AtJoint,
    Between,
    Component,
    Cylinder,
    OnMember,
    OnSpan,
    OnSupport,
    Owner,
    Piece,
    Schedule,
    Stay,
)
from openline.structures.sections import EqualAngle, Pipe
from openline.structures.supports import Hold, Support, VSeat, Wire

PIPE = Pipe(u.mm(324), u.mm(13))
FIXED = Restraint(
    across=True, along=True, up=True, rotation_across=True, rotation_along=True, rotation_up=True
)
A = Point(u.m(-3), u.m(0), u.m(8))
B = Point(u.m(3), u.m(0), u.m(8))
STRING = InsulatorString(hold=Hold.SUSPENSION, design_length=u.m(2))
WIND = m.Wind(speed=u.m_per_s(20), direction=u.degrees(0), density=u.kg_per_m3(1.2), drag=1.5)
ICE = m.Ice(thickness=u.mm(10), density=u.kg_per_m3(900))
CLAMP = Support(Wire.PHASE, B, Hold.CLAMP, joints=("B",))
SINGLE = Support(Wire.PHASE, B, Hold.SUSPENSION, joints=("B",))
V = Support(
    Wire.PHASE, Point(u.m(0), u.m(0), u.m(4)), Hold.V_STRING, mounts=(A, B), joints=("A", "B")
)
SEATED = replace(V, point=V.point.raised(u.m(-1)), seat=VSeat(u.m(1), u.m(1)))


def steel(
    *supports: Support, free: bool = False, section: Pipe | EqualAngle = PIPE
) -> Tower[Ground]:
    piece = Piece.straight(
        A, B, mark="P", role="chord", section=section, behavior=Behavior.FLEXURAL
    )
    schedule = Schedule(
        group="Steel", pieces=(piece,), material=StructuralSteel, density=StructuralSteel.density
    )
    joints = (
        Connection(
            mark="A",
            name="Left",
            point=A,
            members=(Incidence("P", "start", attachment=Attachment.RIGID),),
            restraint=FIXED,
        ),
        Connection(
            mark="B",
            name="Right",
            point=B,
            members=(Incidence("P", "end", attachment=Attachment.RIGID),),
            restraint=None if free else FIXED,
        ),
    )
    return Tower(
        name="Beam",
        datum=Ground((u.m(0),)),
        supports=supports,
        voltages=(),
        line_angles=(),
        bases=(),
        legs=(),
        body=(Body(construction=schedule),),
        crossarms=(),
        peaks=(),
        head=(),
        inventory=Inventory(connections=joints),
        mountings=tuple(Mounting(at=s, insulator=STRING if s.hangs else None) for s in supports),
    )


def span(tower: Tower[Ground], insulator: InsulatorString | None = None) -> m.SpanLoad:
    circuit = Circuit.uniform(
        TERN, (tower.phases,), Strung(u.kn(17.7), u.celsius(15)), insulator=insulator
    )
    line = Line(
        structure=tower,
        height=u.m(0),
        span=u.m(350),
        circuits=(circuit,),
        shields=(),
        earth=Earth(u.ohm_m(100), 10),
    )
    return m.SpanLoad(
        line,
        "start",
        u.celsius(15),
        terminations=(tower.phases[0],) if len(tower.phases) > 1 else (),
    )


def test_hanging_string_and_unilateral_legs() -> None:
    load = m.Equipment(SINGLE, along=u.kn(3), up=u.kn(-4))
    case = m.LoadCase(name="Load", loads=(load,))
    r = m.analyze(steel(SINGLE), case).support(SINGLE)
    assert r.position.along.si == pytest.approx(1.2)
    assert r.position.height.si == pytest.approx(6.4)
    assert r.swing.si == pytest.approx(math.atan2(3, 4))
    assert r.tensions[0].si == pytest.approx(5000)
    assert r.reactions[0].up == u.kn(-4)
    assert r.pins == (r.position,)
    for support in (V, SEATED):
        tower = steel(support)
        balanced = m.LoadCase(name="Gravity", loads=(m.Equipment(support, up=u.kn(-8)),))
        result = m.analyze(tower, balanced).support(support)
        leg = math.hypot(4, 2.5 if support.seat else 3)
        assert [t.si for t in result.tensions] == pytest.approx([1000 * leg] * 2)
        assert isinstance(support.point, Point)
        assert result.position.distance(support.point) < 1e-9
        unbalanced = m.LoadCase(
            name="Slack", loads=(m.Equipment(support, across=u.kn(12), up=u.kn(-8)),)
        )
        released = m.analyze(tower, unbalanced).support(support)
        assert released.tensions[0].si == pytest.approx(math.hypot(12000, 8000))
        assert released.tensions[1].si == 0
        assert A.distance(released.pins[0]) == pytest.approx(leg)
        assert B.distance(released.pins[1]) < leg
        if support.seat:
            assert released.pins[0].distance(released.pins[1]) == pytest.approx(1.0)
    for up in (0, 1):
        inverted = replace(case, loads=(m.Equipment(SINGLE, up=u.kn(up)),))
        with pytest.raises(Missing, match=r"zero resultant|invert"):
            m.analyze(steel(SINGLE), inverted)


def test_moving_yoke_balances_forces_and_moments() -> None:
    case = m.LoadCase(
        name="Three axes", loads=(m.Equipment(SEATED, across=u.kn(2), along=u.kn(4), up=u.kn(-8)),)
    )
    result = m.analyze(steel(SEATED), case).support(SEATED)
    left, right = result.pins
    assert left.distance(right) == pytest.approx(1)
    assert left.height != right.height
    assert sum(f.along.si for f in result.reactions) == pytest.approx(4000)
    assert sum(f.up.si for f in result.reactions) == pytest.approx(-8000)
    assert sum(f.across.si for f in result.reactions) == pytest.approx(2000)
    # Moment of the support forces and applied force about the left mount.
    p = result.position
    assert 6 * result.reactions[1].up.si == pytest.approx(
        -8000 * (p.across.si + 3) - 2000 * (p.height.si - 8)
    )
    for a, b in zip((A, B), result.pins, strict=True):
        assert a.distance(b) == pytest.approx(math.hypot(4, 2.5))
        assert p.distance(b) == pytest.approx(math.hypot(1, 0.5))


def test_strain_ends_and_release() -> None:
    left = Support(Wire.PHASE, A, Hold.STRAIN, joints=("A",))
    right = Support(Wire.PHASE, B, Hold.STRAIN, joints=("B",))
    tower = steel(left, right)
    start = span(tower, InsulatorString(hold=Hold.STRAIN, design_length=u.m(3)))
    end = replace(start, end="end", terminations=(right,))
    case = m.LoadCase(name="Two ends", loads=(start, end))
    r = m.analyze(tower, case)
    assert r.support(left).position.along.si == pytest.approx(-r.support(right).position.along.si)
    assert r.support(left).position.along.si > 0
    assert r.support(right).position.height.si < 8
    assert r.support(left).position.distance(A) == pytest.approx(3)
    assert r.support(left).tensions[0].si == pytest.approx(r.support(right).tensions[0].si)
    assert not replace(end, released=(right,)).pulls
    with pytest.raises(ValueError, match="termination"):
        replace(start, terminations=())
    with pytest.raises(ValueError, match="release"):
        replace(start, released=(right,))
    with pytest.raises(Missing, match="one directed termination"):
        m.analyze(tower, replace(case, loads=(start, start)))


def test_displaced_clamp_preserves_bare_stringing_length() -> None:
    tower = steel(CLAMP)
    start = span(tower)
    move = u.mm(50)
    case = m.LoadCase(
        name="Shift",
        loads=(start, m.Movement(joint="A", along=move), m.Movement(joint="B", along=move)),
    )
    result = m.analyze(tower, case).support(CLAMP)
    assert result.installed == B
    assert result.position.along == move
    assert result.mounts == (result.position,)
    assert not result.tensions
    assert not result.pins
    assert result.swing.si == 0
    old = start.pulls[0].along.si
    new = result.pulls[0].along.si
    assert 0 < new < old

    # Independently integrate tension over arc length at the two chords.
    nodes, weights = np.polynomial.legendre.leggauss(12)
    rigidity = sum(k.si for k in m.stiffness(TERN))

    def unloaded(chord: float, h: float) -> float:
        x = chord * nodes / 2
        ds = np.cosh(m.weight(TERN).si * x / h)
        length = float(chord / 2 * (weights @ ds))
        mean = float(h * chord / 2 * (weights @ (ds**2)) / length)
        return length / (1 + mean / rigidity)

    assert unloaded(start.line.span.si, old) == pytest.approx(
        unloaded(start.line.span.si - move.si, new), rel=1e-10
    )


def test_feedback_and_condensed_derivative() -> None:
    for support in (CLAMP, SINGLE, V):
        tower = steel(support, free=True)
        start = span(tower, STRING if support.hangs else None)
        cross = replace(WIND, direction=u.degrees(75))
        back = replace(
            start,
            end="end",
            bearing=u.degrees(-2),
            wind=cross,
            ice=ICE,
            temperature=u.celsius(-6),
            rise=u.m(-8),
        )
        ahead = replace(
            start,
            line=replace(start.line, span=u.m(270)),
            wind=cross,
            ice=ICE,
            bearing=u.degrees(3),
            rise=u.m(5),
        )
        case = m.LoadCase(
            name="Turn",
            loads=(
                back,
                ahead,
                m.Equipment(support, up=u.kn(-1)),
                m.Load(joint="B", along=u.kn(3)),
            ),
        )
        solution = m.analyze(tower, case, order=2, steps=2, divisions=3)
        result = solution.support(support)
        assert result.pulls != (back.pulls[0], ahead.pulls[0])
        assert solution.residual < 1e-8
        assert sum(r.up.si for r in solution.reactions) == pytest.approx(
            1000 - sum(p.up.si for p in result.pulls)
        )
        assert sum(r.along.si for r in solution.reactions) == pytest.approx(
            -3000 - sum(p.along.si for p in result.pulls)
        )
        coupled = resolve(tower, case).spans
        assert coupled is not None
        shift = np.array([0.015, 0.025, -0.01])
        gradient = coupled.evaluate({"B": shift}, tangent=True)[1]
        for delta in 1e-4 * np.eye(3):
            plus = coupled.evaluate({"B": shift + delta}, tangent=False)[0]
            minus = coupled.evaluate({"B": shift - delta}, tangent=False)[0]
            for mark in support.joints:
                assert gradient[mark, "B"] @ delta == pytest.approx(
                    (plus[mark] - minus[mark]) / 2, rel=5e-5, abs=5e-6
                )


def test_weather_uses_component_stations_and_ice_diameter() -> None:
    beam = steel(CLAMP, free=True)
    item = Component(
        mark="Plate",
        group="Hardware",
        name="Bracket",
        shapes=(beam.pieces["P"].solid,),
        attachment=OnMember("P", u.m(2)),
        mass=u.kg(10),
    )
    clamp = replace(item, mark="Clamp", attachment=AtJoint("B"))
    tower = replace(
        beam, inventory=Inventory(connections=beam.connections, components=(item, clamp))
    )
    wind = replace(
        WIND,
        exposure=(
            m.Exposure(1.2, above=u.m(8)),
            m.Exposure(0.5, marks=("P",)),
            m.Exposure(0, below=u.m(8)),
        ),
        areas=(("Plate", u.m2(0.2)), ("Clamp", u.m2(0.1))),
    )
    ice = replace(
        ICE,
        exposure=(m.Exposure(0.5, marks=("P",)),),
        volumes=(("Plate", u.m3(0.01)), ("Clamp", u.m3(0.02))),
    )
    drag = m.LoadCase(name="Wind", loads=(wind,))
    frost = m.LoadCase(name="Ice", loads=(ice,))
    case = m.Combination(name="Iced", cases=((1.3, drag), (1.1, frost)))
    r = m.analyze(tower, case)
    assert r.case == case
    f = r.reaction("A")
    q = 240 * 1.5 * 1.2 * 1.3
    width = (0.324 + 2 * 0.005) * 0.5
    assert f.along.si == pytest.approx(-q * (6 * width + 0.3))
    assert f.moment_up.si == pytest.approx(-q * (18 * width + 0.2 * 2 + 0.1 * 6))
    w = 1.1 * 900 * u.GRAVITY
    coating = math.pi * 0.005 * (0.324 + 0.005)
    assert f.up.si == pytest.approx(w * (6 * coating + 0.03))
    assert f.moment_along.si == pytest.approx(-w * (18 * coating + 0.01 * 2 + 0.02 * 6))
    dry = m.analyze(tower, drag)
    assert dry.reaction("A").along.si == pytest.approx(-240 * 1.5 * 1.2 * (6 * 0.324 * 0.5 + 0.3))
    assert not m.readiness(tower, replace(drag, loads=(WIND,))).ready
    with pytest.raises(Missing, match="ice volume"):
        m.analyze(tower, replace(frost, loads=(ICE,)))
    with pytest.raises(ValueError, match="coating"):
        replace(case, cases=((1.0, frost), (1.0, frost)))
    with pytest.raises(ValueError, match="exposure"):
        replace(span(tower), wind=wind)


def test_ice_on_a_square_corner_angle() -> None:
    angle = EqualAngle(u.mm(100), u.mm(8))
    tower = steel(CLAMP, section=angle)
    case = m.LoadCase(name="Ice", loads=(ICE,))
    r = m.analyze(tower, case)
    # Four leg lengths of straight strips, five outer quarter-circles
    # and one twice-covered square at the re-entrant corner.
    area = 0.4 * 0.01 + 5 * math.pi / 4 * 0.01**2 - 0.01**2
    assert sum(x.up.si for x in r.reactions) == pytest.approx(6 * area * 900 * u.GRAVITY)
    with pytest.raises(ValueError, match="exposure"):
        m.Exposure(0.5, above=u.m(8), below=u.m(2))
    with pytest.raises(ValueError, match="unknown"):
        m.analyze(tower, replace(case, loads=(replace(ICE, volumes=(("Unknown", u.m3(0)),)),)))


def test_direct_and_suspended_string_loads_balance_at_the_two_upper_pins() -> None:
    from openline.limits import serviceability

    frame = steel(V)
    item = Component(
        mark="D",
        name="Disc",
        group="String",
        shapes=(frame.pieces["P"].solid,),
        support=0,
        owner=Owner.STRING,
        attachment=OnSupport(leg=0, fraction=0.25),
        mass=u.kg(100),
    )
    cable = replace(item, mark="C", owner=Owner.CONDUCTOR, attachment=OnSpan())
    link = replace(
        item,
        mark="L",
        owner=Owner.TOWER,
        support=None,
        attachment=Between(AtJoint("A"), AtJoint("B")),
    )
    model = replace(
        frame, inventory=Inventory(components=(item, cable, link), connections=frame.connections)
    )
    ice = replace(ICE, volumes=(("D", u.m3(1 / 9)), ("L", u.m3(0))))
    case = m.LoadCase(name="Mass", loads=(m.SelfWeight(), ice))
    result = m.analyze(model, case)
    state = result.support(V)
    weight = 200 * u.GRAVITY
    left, right = state.reactions
    assert left.up.si == pytest.approx(-weight * 0.875)
    assert right.up.si == pytest.approx(-weight * 0.125)
    assert state.tensions[0].si == pytest.approx(weight * 0.125 * 5 / 4)
    assert abs(result.reaction("A").up.si - result.reaction("B").up.si) == pytest.approx(
        0.75 * weight
    )
    scores = serviceability.check(
        result, hardware=(serviceability.Hardware(support=V, reaction=u.kn(1)),)
    )
    assert len(scores.failed) == 1
    assert scores.failed[0].load == left
    direct = replace(item, attachment=OnSupport(leg=0, fraction=0.0))
    fixed = replace(frame, inventory=Inventory(components=(direct,), connections=frame.connections))
    only = m.analyze(fixed, m.LoadCase(name="Direct", loads=(m.SelfWeight(),)))
    assert not only.supports
    assert (only.reaction("A").up - only.reaction("B").up).si == pytest.approx(100 * u.GRAVITY)
    with pytest.raises(ValueError, match="weather load from the span"):
        m.analyze(model, replace(case, loads=(replace(ice, volumes=(("C", u.m3(1)),)),)))
    with pytest.raises(ValueError, match="valid supporting mount"):
        replace(
            frame,
            inventory=Inventory(
                components=(replace(item, attachment=OnSupport(leg=2)),),
                connections=frame.connections,
            ),
        )
    with pytest.raises(ValueError, match="partial"):
        OnSupport(fraction=0.8)
    with pytest.raises(ValueError, match="distinct"):
        Between(AtJoint("A"), AtJoint("A"))


@pytest.mark.parametrize("across", [-2, 2])
def test_stay_transfers_force_and_half_the_weight_to_its_anchor(across: int) -> None:
    from openline.mechanical._mass import placements

    tower = steel(SINGLE)
    anchor = Stay("A", u.kn_per_m(50))
    center = B.raised(u.m(-2))
    item = Component(
        mark="S",
        name="Stay",
        group="Equipment",
        owner=Owner.STRING,
        support=0,
        mass=u.kg(100),
        shapes=(Cylinder(A, center, radius=u.mm(50)),),
        attachment=anchor,
    )
    tower = replace(tower, inventory=Inventory(components=(item,), connections=tower.connections))
    assert placements(tower)["S"] == ((AtJoint("A"), 0.5), ((SINGLE, None), 0.5))
    case = m.LoadCase(name="Braced", loads=(m.Equipment(SINGLE, across=u.kn(across), up=u.kn(-8)),))
    result = m.analyze(tower, case)
    state = result.support(SINGLE)
    (stay,) = state.stays
    assert stay.mark == "S"
    assert stay.anchor == A
    assert stay.extension.si == pytest.approx(state.position.distance(A) - center.distance(A))
    assert stay.axial.si == pytest.approx(50_000 * stay.extension.si)
    assert stay.axial.si * across > 0
    reaction = stay.reaction
    assert reaction.joint == "A"
    assert reaction.across.si == pytest.approx(
        stay.axial.si * (state.position.across - A.across).si / state.position.distance(A)
    )
    (upper,) = state.reactions
    assert (upper.across + reaction.across).si == pytest.approx(across * 1000)
    assert (upper.up + reaction.up).si == pytest.approx(-8000)
    assert sum(f.up.si for f in result.reactions) == pytest.approx(8000)
    assert sum(f.across.si for f in result.reactions) == pytest.approx(-across * 1000)
    assert 6 * upper.up.si == pytest.approx(
        -8000 * (state.position.across.si + 3) - across * 1000 * (state.position.height.si - 8)
    )
    limits = serviceability.Hardware(support=SINGLE, stay=u.kn(1), travel=u.mm(100))
    rows = serviceability.check(result, hardware=(limits,))
    assert [c.rule for c in rows.failed] == ["Stay force"]
    assert rows.failed[0].load == reaction
    bare = m.analyze(steel(SINGLE), case)
    assert len(serviceability.check(bare, hardware=(limits,)).missing) == 2
    with pytest.raises(ValueError, match="stiffness"):
        replace(anchor, stiffness=u.kn_per_m(0))
    from openline.structures.sections import Pipe

    link = serviceability.Link(
        modulus=u.gpa(35), fitting=u.kn(10), hub=u.kn(15), terminals=u.mm(200), dry_arc=u.m(1)
    )
    check = serviceability.Hardware(support=SINGLE, link=link)
    no_core = serviceability.check(result, hardware=(check,))
    assert [c.rule for c in no_core.missing] == ["Stay buckling"]
    fitted = replace(item, attachment=replace(anchor, core=Pipe(u.mm(90), u.mm(10))))
    supported = replace(
        tower, inventory=Inventory(components=(fitted,), connections=tower.connections)
    )
    verified = serviceability.check(m.analyze(supported, case), hardware=(check,))
    assert not verified.missing
    buckling = next(c for c in verified.checks if c.rule == "Stay buckling")
    expected = math.pi**3 * 35e9 * (0.09**4 - 0.07**4) / (64 * A.distance(state.position) ** 2)
    assert isinstance(buckling.resistance, u.Force)
    assert buckling.resistance.si == pytest.approx(expected)
    invalid = replace(item, attachment=replace(anchor, joint="unknown"))
    with pytest.raises(ValueError, match="joint"):
        Inventory(components=(invalid,), connections=tower.connections).check(
            tower.pieces, tower.supports
        )


def test_stay_tangent_tracks_the_displaced_string_and_anchor() -> None:
    from openline.mechanical._span.suspension import Stays, Suspension
    from openline.structures._spatial import Array

    points = np.array([[-3.0, 0.0, 8.0], [3.0, 0.0, 8.0], [0.0, -2.0, 8.0], [0.0, 2.0, 8.0]])
    center = np.array([0.0, 0.0, 4.0])
    lengths = np.linalg.norm(points[2:] - center, axis=1)
    strings = Suspension((5.0, 5.0))

    def solve(coords: Array, *, tangent: bool = False) -> tuple[Array, Array | None]:
        links = Stays(coords[2:], lengths, np.full(2, 50000.0))
        state, jac = strings.solve(
            coords[:2],
            lambda _: np.array([0.0, 2000.0, -8000.0]),
            center,
            tangent=tangent,
            stays=links,
        )
        return state.forces.ravel(), jac

    f, jac = solve(points, tangent=True)
    assert jac is not None
    assert f.reshape((-1, 3)).sum(axis=0) == pytest.approx([0, 2000, -8000])
    h = 1e-5
    change = np.column_stack(
        [
            (solve(points + delta)[0] - solve(points - delta)[0]) / (2 * h)
            for delta in (h * np.eye(points.size)).reshape((-1, 4, 3))
        ]
    )
    assert jac == pytest.approx(change, rel=1e-6, abs=1e-4)


def test_modes_include_the_condensed_clamp_tangent() -> None:
    tower = steel(CLAMP, free=True)
    ahead = span(tower)
    response = m.analyze(
        tower,
        m.LoadCase(
            name="Taut",
            loads=(ahead, replace(ahead, end="end"), m.Load(joint="B", across=u.kn(-10))),
        ),
    )
    bare = m.modes(tower, count=2)
    loaded = m.modes(tower, count=2, preload=response)
    assert len(loaded) == 2
    assert loaded[0].frequency != bare[0].frequency
    assert all(shape.residual is not None and shape.residual < 1e-7 for shape in loaded)
    result = m.buckling(response, count=1)
    assert result.factors[0] > 1
    assert result.modes[0].residual is not None
