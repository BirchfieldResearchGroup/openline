"""Small independent equilibrium, strength and rating examples."""

import math
from dataclasses import replace

import numpy as np
import pytest

from openline import geometry, ratings
from openline import mechanical as m
from openline import units as u
from openline.limits import asce10, axial, fatigue, foundations, serviceability
from openline.limits.asce10._pattern import pattern, rows, weld_group
from openline.limits.results import Checks
from openline.records import Missing
from openline.structures._spatial import xyz
from openline.structures.schedule import AxialCapacity

from .test_coupled import CLAMP, ICE, WIND, span, steel
from .test_equilibrium import Steel, bar
from .test_equilibrium import tower as make_tower
from .test_resistance import _frame, _pull
from .test_study import case


def test_release_matches_a_single_axial_oscillator() -> None:
    t = bar()
    before = m.analyze(t, case("Pull", 1000))
    after = m.analyze(t, case("Released", 0))
    # Consistent bar mass at the free end is rho A L/3.
    period = math.tau / math.sqrt(3 * Steel.modulus.si / (Steel.density.si * 5**2))
    history = list(
        m.transient(
            before,
            after,
            step=u.seconds(period / 100),
            steps=100,
            damping=0.0,
            frequency=u.hz(1),
            joints=("B",),
            members=("P",),
        )
    )
    assert len(history) == 101
    assert history[0].members[0].axial.si == pytest.approx(1000)
    assert history[50].members[0].axial.si == pytest.approx(-1000, rel=1e-5)
    assert history[-1].displacements[0].across.si == pytest.approx(1000 / 40e6, rel=1e-5)


def test_range_count_and_damage() -> None:
    curve = fatigue.Curve(stress=u.mpa(40), cycles=1e6, slope=3.0)
    values = [u.mpa(x) for x in (0, 20, 20, 40, 20, 40, 0)]
    # One full 20 MPa cycle within two half cycles at 40 MPa.
    assert fatigue.damage(values, curve=curve) == pytest.approx(1.125e-6)
    assert fatigue.damage([u.mpa(1)] * 3, curve=curve) == 0.0


def test_bracketed_rating_rechecks_the_boundary() -> None:
    t = bar()

    def evaluate(force: u.Force) -> Checks:
        r = m.analyze(t, case("Force", force.si))
        return serviceability.check(r, joints=(serviceability.Joint(mark="B", horizontal=u.mm(1)),))

    r = ratings.structural(evaluate, lower=u.kn(1), upper=u.kn(80), tolerance=u.n(1))
    assert r.capacity.si <= 40000 <= r.failed.si
    assert r.failed.si - r.capacity.si <= 1
    assert r.failure.mark == "B"
    with pytest.raises(ValueError, match=r"bracket|upper"):
        ratings.structural(evaluate, lower=u.kn(1), upper=u.kn(10), tolerance=u.n(5))

    def incomplete(force: u.Force) -> Checks:
        return asce10.check(m.analyze(t, case("Force", force.si)), basis=asce10.Basis())

    with pytest.raises(Missing, match="incomplete"):
        ratings.structural(incomplete, lower=u.kn(1), upper=u.kn(80), tolerance=u.n(1))


def test_rating_rejects_a_dropped_load_case() -> None:
    tower = bar()
    limit = serviceability.Joint(mark="B", horizontal=u.mm(1))

    def evaluate(force: u.Force) -> Checks:
        study = m.study(tower, (case("Force", force.si), case("Twice", force.si * 2)))
        source = study if force.si <= 10_000 else study.response("Force")
        return serviceability.check(source, joints=(limit,))

    with pytest.raises(Missing, match="coverage changed"):
        ratings.structural(evaluate, lower=u.kn(1), upper=u.kn(80), tolerance=u.n(1))


def test_rating_rejects_a_changed_limit_on_the_same_joint() -> None:
    tower = bar()

    def evaluate(force: u.Force) -> Checks:
        response = m.analyze(tower, case("Force", force.si))
        limit = serviceability.Joint(mark="B", horizontal=u.mm(1 if force.si < 10000 else 1.5))
        return serviceability.check(response, joints=(limit,))

    with pytest.raises(Missing, match="coverage changed"):
        ratings.structural(evaluate, lower=u.kn(1), upper=u.kn(80), tolerance=u.n(1))


def test_rating_rejects_a_dropped_rule_at_an_unchanged_joint() -> None:
    model = bar()
    limit = serviceability.Joint(mark="B", horizontal=u.mm(1), vertical=u.mm(2))

    def evaluate(force: u.Force) -> Checks:
        response = m.analyze(model, case("Force", force.si))
        checks = serviceability.check(response, joints=(limit,))
        if force.si > 10000:
            return replace(checks, checks=checks.checks[:1])
        return checks

    with pytest.raises(Missing, match="rule coverage"):
        ratings.structural(evaluate, lower=u.kn(1), upper=u.kn(80), tolerance=u.n(1))


def test_rating_follows_a_member_from_compression_into_tension() -> None:
    model = bar()
    capacity = AxialCapacity(tension=u.kn(40), compression=u.kn(20))
    p = replace(model.pieces["P"], capacity=capacity)
    joints = [
        replace(j, members=(replace(j.members[0], capacity=capacity),)) for j in model.connections
    ]
    frame = make_tower((p,), *joints)

    def evaluate(force: u.Force) -> Checks:
        return axial.check(m.analyze(frame, case("Force", force.si - 10000)))

    result = ratings.structural(evaluate, lower=u.kn(1), upper=u.kn(80), tolerance=u.n(1))
    assert result.capacity.si <= 50000 <= result.failed.si
    assert result.failure.rule == "Tension"
    zero = ratings.structural(
        lambda f: axial.check(m.analyze(frame, case("Pull", f.si))),
        lower=u.kn(0),
        upper=u.kn(80),
        tolerance=u.n(1),
    )
    assert zero.capacity == u.kn(40)


def test_linear_pier_pressure_equilibrium() -> None:
    design = foundations.Pier(
        diameter=u.m(2), embedment=u.m(3), tip=u.mpa(1), friction=u.mpa(0.1), lateral=u.mpa(0.2)
    )
    # Uniform 20 kPa lateral pressure acts at mid-depth. Applied torque
    # and uplift interact at the circular perimeter.
    action = m.Load(
        joint="A", across=u.kn(120), moment_along=u.kn_m(-180), up=u.kn(30), moment_up=u.kn_m(40)
    )
    skin, side = design._checks("Test", action, ())
    assert skin.utilization == pytest.approx(50 / (6 * math.pi * 100))
    assert side.utilization == pytest.approx(0.1)


def test_eccentric_group_recovers_all_six_actions() -> None:
    points = {
        "a": np.array([1.0, 1.0, 0.0]),
        "b": np.array([1.0, -1.0, 0.0]),
        "c": np.array([2.0, 0.0, 0.0]),
    }
    for centers in (points, dict(list(points.items())[:2]), {"a": points["a"]}):
        result = pattern(np.zeros(3), centers)
        w = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
        forces = result.forces @ w
        lever = np.array(list(centers.values()))
        resolved = np.concatenate((forces.sum(axis=0), np.cross(lever, forces).sum(axis=0)))
        np.testing.assert_allclose(resolved + result.residual @ w, w, atol=1e-10)
        if len(centers) == 3:
            np.testing.assert_allclose(result.residual @ w, 0.0, atol=1e-10)


def test_straight_rupture_paths_include_partial_rows_and_deduct_bores() -> None:
    from openline.structures.connections import Hole
    from openline.structures.geometry import Point

    layer = []
    for name, x in (("B", 80), ("C", 160), ("A", 0)):
        start = Point(u.mm(x), u.m(0), u.m(0))
        h = Hole(start, start.raised(u.mm(12)), diameter=u.mm(22), part="L", bolt=name)
        layer.append((h, 0.018, 0.012))
    paths = list(rows(layer))
    assert sorted(len(path.bolts) for path in paths) == [2, 2, 3]
    full = next(path for path in paths if len(path.bolts) == 3)
    assert full.shear == pytest.approx((0.018 + 2 * (0.080 - 0.022)) * 0.012)
    assert full.tension == pytest.approx(0.018 * 0.012)


def test_weld_tractions_recover_the_original_wrench() -> None:
    from openline.structures.connections import Incidence, Weld
    from openline.structures.geometry import Point

    # Two unequal runs in space. Integrate endpoint tractions with independent
    # two-point Gauss quadrature and sum forces and moments at the datum.
    first = Point(u.mm(120), u.mm(30), u.mm(-50))
    other = Point(u.mm(200), u.mm(-60), u.mm(0))
    runs = (
        Weld(first, first.raised(u.mm(140)), throat=u.mm(5)),
        Weld(other, other.raised(u.mm(210)), throat=u.mm(8)),
    )
    origin = np.array([0.35, -0.13, 0.05])
    demand = np.array([11500.0, -7200.0, 5100.0, -150.0, 410.0, 570.0])
    stresses = weld_group(origin, runs) @ demand
    total = np.zeros(6)
    for k, line in enumerate(runs):
        area = line.start.distance(line.end) * line.throat.si
        for x in (-1 / math.sqrt(3), 1 / math.sqrt(3)):
            q = (x + 1) / 2
            arm = xyz(line.start) * (1 - q) + xyz(line.end) * q - origin
            force = ((1 - q) * stresses[k] + q * stresses[k + len(runs)]) * area / 2
            total[:3] += force
            total[3:] += np.cross(arm, force)
    np.testing.assert_allclose(total, demand, rtol=1e-12)
    with pytest.raises(ValueError, match="separated"):
        weld_group(origin, runs[:1])
    with pytest.raises(ValueError, match="distinct"):
        Incidence("M", "end", welds=(runs[0], runs[0]))
    with pytest.raises(ValueError, match="throat"):
        replace(runs[0], throat=u.mm(0))


def test_direct_uses_solved_moments_once() -> None:
    t = _frame()
    case2 = m.LoadCase(
        name="Beam", loads=(*_pull(-2).loads, m.Distributed(member="P", up=u.n_per_m(-100)))
    )
    response = m.analyze(t, case2, order=2, divisions=6)
    b = asce10.Bending(moments=(u.kn_m(5),) * 2, lengths=(u.m(5),) * 2, direct=True)
    member = asce10.Member(mark="P", role="brace", slenderness=100, bending=b, shear=u.kn(10))
    group = asce10.check(response, basis=asce10.Basis(members=(member,))).member("P")
    row = next(c for c in group.checks if c.rule == "Compression and bending")
    assert "direct" in row.clause
    compression = next(c for c in group.checks if c.rule == "Compression")
    assert compression.utilization is not None
    mid = response.member("P").at(u.m(2.5))
    moment = math.hypot(mid.moment_y.si, mid.moment_z.si)
    assert row.utilization == pytest.approx(compression.utilization + moment / 5000, rel=1e-6)


def test_line_cases_and_explicit_factors() -> None:
    t = steel(CLAMP, free=True)
    ahead = span(t)
    loads = m.LineLoads(replace(ahead, end="end"), ahead, 1.8)
    storm = loads.case("Storm", wind=WIND, ice=ICE)
    assert len(loads.releases()) == 2
    factors = m.Factors(name="Trial", gravity=1.1, spans=1.3, wind=1.5, ice=1.2)
    (combined,) = factors.apply([storm])
    assert tuple(f for f, _ in combined.cases) == (1.1, 1.3, 1.3, 1.5, 1.2)
    assert m.analyze(t, combined).residual < 1e-8


def test_line_accessories_resolve_once_in_drawings_and_gravity(
    installed_span: geometry.Assembly,
) -> None:
    from openline.catalog.hardware.damper import STOCKBRIDGE_1_2
    from openline.catalog.hardware.disc_string import SUSPENSION_765_35
    from openline.catalog.structures.tower import PATAGOTITAN
    from openline.lines import Line

    line = installed_span.design
    assert isinstance(line, Line)
    (circuit,) = line.circuits
    fitted = replace(SUSPENSION_765_35, name="Fitted V")
    updated = replace(circuit, phases=tuple(replace(p, insulator=fitted) for p in circuit.phases))
    selected = replace(line, circuits=(updated,))
    installed = geometry.assemble(selected)
    assert (
        len(
            {(item.station, item.mark) for item in installed.items if item.name == "insulated stay"}
        )
        == 24
    )
    bare = replace(line, shields=tuple(replace(s, dampers=()) for s in line.shields))

    def weight(design: Line) -> tuple[float, float]:
        ends = m.LineLoads(
            m.SpanLoad(design, "end", u.celsius(15)),
            m.SpanLoad(design, "start", u.celsius(15)),
            1.8,
        )
        solved = m.analyze(PATAGOTITAN, ends.case("Gravity"))
        assert sum(len(s.stays) for s in solved.supports) == 12
        # The displaced clamps change the vertical catenary reactions.
        # Compare accessory loads at identical seats, then close equilibrium
        # against the actual pulls to detect duplicate drawing-stub masses.
        installed = -sum(p.up.si for span in (ends.back, ends.ahead) for p in span.pulls)
        frame = sum(load.up.si for load in solved.reactions) + sum(
            p.up.si for s in solved.supports for p in s.pulls
        )
        return installed, frame

    assert STOCKBRIDGE_1_2.mass is not None
    loaded, steel_weight = weight(selected)
    unloaded, bare_weight = weight(bare)
    assert loaded - unloaded == pytest.approx(8 * STOCKBRIDGE_1_2.mass.si * u.GRAVITY, rel=1e-10)
    assert steel_weight == pytest.approx(bare_weight, abs=1e-4)


def test_displaced_gap_follows_the_live_end(installed_span: geometry.Assembly) -> None:
    from openline.catalog.structures.tower import PATAGOTITAN
    from openline.lines import Line

    line = installed_span.design
    assert isinstance(line, Line)
    ends = m.LineLoads(
        m.SpanLoad(line, "end", u.celsius(15)), m.SpanLoad(line, "start", u.celsius(15)), 1.8
    )
    wind = m.Wind(
        speed=u.m_per_s(25), direction=u.degrees(90), density=u.kg_per_m3(1.225), drag=1.0
    )
    solved = m.analyze(PATAGOTITAN, ends.case("Across", wind=wind))
    gap = geometry.strike(solved, "A")
    assert gap.gap.si == pytest.approx(5.140870, abs=1e-4)
    assert gap.live_point.distance(gap.steel_point) == pytest.approx(gap.gap.si)
    assert gap.gap != geometry.strike(PATAGOTITAN, "A").gap

    # This particular pair touched under wind despite clearing at installation.
    clearance = serviceability.Clearance(
        mark="Outer string", first=("stay-C-3",), second=("disc-180",), minimum=u.mm(10)
    )
    checks = serviceability.check(solved, clearances=(clearance,))
    assert checks.status == "pass"
    row = checks.clearance("Outer string").checks[0]
    assert isinstance(row.resistance, u.Length)
    assert row.resistance > u.mm(10)
    with pytest.raises(ValueError, match="disjoint"):
        geometry.separation(solved, ("disc-1",), ("disc-1",))
    with pytest.raises(Missing, match="no geometry"):
        geometry.separation(solved, ("unknown",), ("disc-1",))


def test_finite_release_time_matches_a_ramped_oscillator() -> None:
    structure = bar()
    before = m.analyze(structure, case("Pull", 1000))
    after = m.analyze(structure, case("Free", 0))
    period = math.tau / math.sqrt(3 * Steel.modulus.si / (Steel.density.si * 5**2))
    # A linear release over one period leaves the oscillator at rest.
    frames = list(
        m.transient(
            before,
            after,
            step=u.seconds(period / 250),
            steps=250,
            damping=0.0,
            frequency=u.hz(1),
            joints=("B",),
            release=u.seconds(period),
        )
    )
    amplitude = before.displacement("B").across.si
    assert frames[125].displacements[0].across.si == pytest.approx(amplitude / 2, abs=1e-9)
    assert abs(frames[-1].displacements[0].across.si) < 2e-9
    with pytest.raises(ValueError, match="release duration"):
        next(
            m.transient(
                before,
                after,
                step=u.seconds(period),
                steps=1,
                damping=0.0,
                frequency=u.hz(1),
                joints=("B",),
                release=u.seconds(0),
            )
        )


def test_pier_bearings_integrate_traction_and_preserve_the_toe_disk_inertia() -> None:
    from openline.structures.foundations import SoilCurve

    from .test_equilibrium import point

    pier = foundations.Pier(
        diameter=u.m(2), embedment=u.m(3), tip=u.mpa(1), friction=u.mpa(0.1), lateral=u.mpa(0.2)
    )
    springs = pier.springs(point(0), tip=u.mm(20), shaft=u.mm(10), lateral=u.mm(30))
    toe = [b for b in springs.bearings if b.point.height == u.m(-3)]
    assert len(toe) == 8
    total = moment = 0.0
    for site in toe:
        assert isinstance(site.stiffness, SoilCurve)
        force = -site.stiffness.points[0][1].si
        assert site.stiffness.points[-1][1] == u.n(0)
        total += force
        moment += force * site.point.across.si**2
    assert total == pytest.approx(1e6 * math.pi)
    assert moment == pytest.approx(total / 4)


def test_cranked_terminal_shear_and_bending() -> None:
    from openline.limits._terminals import _stress

    axis = np.array([1.0, 0.0, 0.0])
    radius = 0.04
    force = 1200 * axis
    arm = np.array([0.0, 0.15, 0.0])
    moment = np.cross(arm, force)
    peak = _stress(force, moment, axis, radius)
    assert peak == pytest.approx(1200 / (math.pi * radius**2) + 4 * 180 / (math.pi * radius**3))
    assert _stress(-force, -moment, axis, radius) == pytest.approx(peak)


def test_critical_stagger_chain_can_skip_a_gauge() -> None:
    from openline.limits.asce10._members import _deduction

    # AISC Design Examples V14.0, D.9. Dimensions in inches for this calculation.
    holes = [(2.0, 0.0, 0.875), (5.0, 2.5, 0.875), (9.0, 2.5, 0.875), (12.0, 0.0, 0.875)]
    assert 14 - _deduction(holes) == pytest.approx(11.5416666667)
    assert _deduction([*holes, (6.0, 100.0, 0.875)]) == pytest.approx(_deduction(holes))
    assert _deduction([(0.0, 1.0, 1.0), (0.0, 2.0, 1.0), (2.0, 1.0, 1.0)]) == 2.0


def test_joint_authoring_only_joins_explicit_endpoints() -> None:
    from openline.structures.connections import Attachment, Inventory, Restraint

    from .test_equilibrium import point

    p = bar().pieces["P"]
    q = replace(p, mark="Q")
    inv = Inventory.at_ends([p, q], attachment=Attachment.PINNED)
    assert len(inv.connections) == 2
    assert len(inv.connections[0].members) == 2
    with pytest.raises(ValueError, match="duplicate"):
        Inventory.at_ends([p, p], attachment=Attachment.PINNED)
    with pytest.raises(ValueError, match="endpoints"):
        Inventory.at_ends(
            [p], attachment=Attachment.PINNED, restraints={point(1): Restraint(up=True)}
        )


def test_spatial_truss_becomes_a_schedule_without_inventing_depth() -> None:
    from openline.catalog.structures.tower import APATOSAURUS
    from openline.structures.geometry import Face
    from openline.structures.members import Behavior, Role, Truss
    from openline.structures.schedule import Schedule
    from openline.structures.sections import EqualAngle

    raw = next(p.construction for p in APATOSAURUS.parts if isinstance(p.construction, Truss))
    stock = {role: EqualAngle(u.mm(90), u.mm(8)) for role in Role}
    schedule = Schedule.from_truss(
        raw, group="Truss", prefix="T", sections=stock, material=Steel, behavior=Behavior.FLEXURAL
    )
    assert len(schedule.pieces) == len(raw.bars)
    for bar_, piece in zip(raw.bars, schedule.pieces, strict=True):
        assert (bar_.start, bar_.end) == (piece.start, piece.end)
    with pytest.raises(Missing, match="three dimensions"):
        Schedule.from_truss(
            replace(raw, face=Face.TRANSVERSE),
            group="Elevation",
            prefix="E",
            sections=stock,
            material=Steel,
            behavior=Behavior.AXIAL,
        )
