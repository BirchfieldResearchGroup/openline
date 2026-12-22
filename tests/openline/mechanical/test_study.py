"""Equilibrium, applied forces, foundations and stability under initial stress."""

import math
from dataclasses import replace

import pytest

from openline import mechanical as m
from openline import units as u
from openline.records import Missing
from openline.structures.connections import Attachment, Inventory
from openline.structures.foundations import Bearing, SoilCurve, Springs
from openline.structures.members import Behavior
from openline.structures.schedule import Component, Cylinder, OnMember

from .test_equilibrium import EI, GUIDE, PIN, bar, beam, point


def case(name: str, force: float) -> m.LoadCase:
    return m.LoadCase(name=name, loads=(m.Load(joint="B", across=u.n(force)),))


def test_unfinished_study_is_never_a_design_envelope() -> None:
    t = bar(Behavior.TENSION_ONLY)
    pull = case("Pull", 100)
    bad = m.LoadCase(name="Absent", loads=(m.Load(joint="X", up=u.kn(2)),))
    result = m.study(t, [pull, case("Push", -100), bad], order=2, steps=2)
    assert not result.converged
    assert [c.name for c in result.failed] == ["Push"]
    assert [c.name for c in result.incomplete] == ["Absent"]
    assert tuple(s.factor for s in result.response("Pull").history) == (0.5, 1)
    assert result.response("Pull").member("P").axial.si == pytest.approx(100)
    with pytest.raises(Missing, match="Push, Absent"):
        _ = result.envelope
    with pytest.raises(Missing, match="unknown joint"):
        result.response("Absent")
    with pytest.raises(ValueError, match="distinct"):
        m.study(t, [pull, pull])


def test_study_collects_both_load_and_model_issues() -> None:
    t = beam()
    unattached = replace(t, inventory=Inventory(connections=t.connections[:1]))
    absent = m.LoadCase(name="Absent", loads=(m.Load(joint="X", up=u.n(-10)),))
    (c,) = m.study(unattached, (absent,)).incomplete
    assert any(i.mark == "P" and i.at == "end" for i in c.issues)
    assert any("unknown joint X" in i.reason for i in c.issues)


def test_exact_rotated_bar_has_no_spurious_strain() -> None:
    t = bar(fixed=True)
    movement = m.Movement(joint="B", across=u.m(-2), up=u.m(4))
    r = m.analyze(t, m.LoadCase(name="Rotate", loads=(movement,)), order=2)
    assert r.member("P").axial.si == pytest.approx(0, abs=1e-8)
    stretch = replace(movement, across=u.m(-1.97), up=u.m(4.04))
    r = m.analyze(t, m.LoadCase(name="Pull", loads=(stretch,)), order=2)
    assert r.member("P").axial.si == pytest.approx(2e6)
    assert r.reaction("B").up.si == pytest.approx(1.6e6)
    assert r.reaction("B").across.si == pytest.approx(1.2e6)


def test_member_weight_is_applied_once_at_the_cut() -> None:
    t = beam()
    fitting = Component(
        mark="F",
        name="Fitting",
        group="Extras",
        mass=u.kg(50),
        shapes=(Cylinder(start=point(2), end=point(2, 0, 0.1), radius=u.mm(20)),),
        attachment=OnMember("P", u.m(2)),
    )
    loaded = replace(t, inventory=Inventory(connections=t.connections, components=(fitting,)))
    g = m.LoadCase(name="Weight", loads=(m.SelfWeight(),))
    a = m.analyze(t, g)
    b = m.analyze(loaded, g)
    assert len(b.concentrated) == 1
    assert b.concentrated[0].up.si == pytest.approx(-50 * u.GRAVITY)
    assert (b.reaction("A").up - a.reaction("A").up).si == pytest.approx(50 * u.GRAVITY)
    assert abs((b.reaction("A").moment_along - a.reaction("A").moment_along).si) == pytest.approx(
        100 * u.GRAVITY
    )
    assert b.member("P").segments[0].end == u.m(2)
    assert (
        b.foundation("A", point=point(2)).moment_along
        - a.foundation("A", point=point(2)).moment_along
    ).si == pytest.approx(0, abs=1e-8)
    unloaded = m.modes(t, divisions=5, count=1)[0].frequency
    loaded_frequency = m.modes(loaded, divisions=5, count=1)[0].frequency
    assert unloaded
    assert loaded_frequency
    assert loaded_frequency < unloaded


def test_bearing_response_and_separation() -> None:
    soil = SoilCurve(((u.m(-1), u.n(-2000)), (u.m(0), u.n(0)), (u.m(1), u.n(0))))
    bearing = Bearing(point=point(5), axis=(0.0, 0.0, 1.0), stiffness=soil)
    t = beam(springs=Springs(bearings=(bearing,)))

    def solve(force: float) -> float:
        c = m.LoadCase(name="Test", loads=(m.Load(joint="B", up=u.n(force)),))
        return m.analyze(t, c, steps=3).displacement("B").up.si

    k = 3 * EI / 125
    assert solve(-10) == pytest.approx(-10 / (k + 2000))
    assert solve(10) == pytest.approx(10 / k)
    with pytest.raises(Missing, match="outside"):
        solve(-10000)
    with pytest.raises(ValueError, match="linear bearing"):
        m.modes(t)
    with pytest.raises(ValueError, match="origin"):
        SoilCurve(((u.m(-1), u.n(-2000)), (u.m(1), u.n(0))))


def test_newton_shortens_trials_outside_a_stiffening_curve() -> None:
    # Initial tangent is deliberately too soft. The first Newton correction
    # falls outside the table but an interior equilibrium exists.
    curve = SoilCurve(((u.mm(-5), u.n(-101)), (u.mm(-1), u.n(-1)), (u.mm(0), u.n(0))))
    bearing = Bearing(point=point(5), axis=(0.0, 0.0, 1.0), stiffness=curve)
    t = beam(springs=Springs(bearings=(bearing,)))
    c = m.LoadCase(name="Test", loads=(m.Load(joint="B", up=u.n(-20)),))
    r = m.analyze(t, c)
    (state,) = r.bearings
    assert state.tangent.si == pytest.approx(25000)
    assert state.displacement.si == pytest.approx(-44 / (25000 + 3 * EI / 125))
    assert state.force.si == pytest.approx(25000 * state.displacement.si + 24)


def test_shifted_rigid_footing_balances_moment() -> None:
    bearing = Bearing(point=point(5, 1), axis=(0.0, 0.0, 1.0), stiffness=u.n_per_m(10000))
    t = beam(springs=Springs(bearings=(bearing,)))
    c = m.LoadCase(name="Test", loads=(m.Load(joint="B", up=u.n(-10)),))
    r = m.analyze(t, c)
    (state,) = r.bearings
    assert state.bearing == bearing
    assert state.tangent == u.n_per_m(10000)
    assert state.displacement.si * 10000 == pytest.approx(state.force.si)
    ground = r.reaction("B")
    assert state.force.si == pytest.approx(-ground.up.si)
    assert ground.up.si > 0
    assert ground.moment_across.si == pytest.approx(ground.up.si)
    assert r.foundation("B", point=bearing.point).moment_across.si == pytest.approx(0, abs=1e-8)


def test_fixed_preload_plus_proportional_load() -> None:
    t = beam(left=PIN, right=GUIDE, start=Attachment.PINNED, end=Attachment.PINNED, through=1)
    load = m.analyze(t, case("Variable", -100), divisions=6)
    fixed = m.analyze(t, case("Fixed", -50), divisions=6)
    critical = m.buckling(load, count=1, preload=fixed)
    assert critical.factors[0] == pytest.approx(math.pi**2 * EI / (25 * 100) - 0.5, rel=2e-5)
    assert critical.modes[0].residual is not None
    assert critical.modes[0].residual < 1e-7
    first = m.modes(t, count=1, preload=fixed)[0]
    ordinary = m.modes(t, count=1, divisions=6)[0]
    assert first.frequency
    assert ordinary.frequency
    assert first.frequency < ordinary.frequency
    assert first.residual is not None
    assert first.residual < 1e-7
    assert first.effective_mass
    assert max(first.effective_mass).si == pytest.approx(39.25 * 8 / math.pi**2, rel=2e-5)
    with pytest.raises(ValueError, match="mesh"):
        m.buckling(load, preload=m.analyze(t, case("Coarse", -10)))
