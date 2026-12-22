"""One line model accepts either construction data or measured wire properties."""

from dataclasses import replace

import numpy as np
import pytest

from openline import electrical, geometry, mechanical
from openline import units as u
from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b232 import TERN
from openline.conductors import Conductor, ImpedancePoint, WireSpec
from openline.hardware import Damper, Spacer
from openline.lines import Line
from openline.records import Missing

TEMPERATURE = u.celsius(15)
FREQUENCY = u.hz(60)


def specified(conductor: Conductor) -> WireSpec:
    return WireSpec(
        diameter=conductor.diameter,
        weight=mechanical.weight(conductor),
        internal=(
            ImpedancePoint(
                temperature=TEMPERATURE,
                frequency=FREQUENCY,
                impedance=electrical.internal_impedance(conductor, TEMPERATURE, FREQUENCY),
            ),
        ),
    )


def test_measurements_enter_the_same_complex_solver(installed_span: geometry.Assembly) -> None:
    base = installed_span.design
    assert isinstance(base, Line)

    def wires(phase: Conductor | WireSpec, shield: Conductor | WireSpec) -> Line:
        (circuit,) = base.circuits
        grouped = replace(
            circuit, phases=tuple(replace(p, conductor=phase) for p in circuit.phases)
        )
        return replace(
            base,
            circuits=(grouped,),
            shields=tuple(replace(s, conductor=shield) for s in base.shields),
        )

    shield = a475_hs.IN_1_2
    catalog = wires(TERN, shield)
    measured = wires(specified(TERN), specified(shield))
    expected = electrical.parameters(catalog, TEMPERATURE, FREQUENCY)
    result = electrical.parameters(measured, TEMPERATURE, FREQUENCY)
    np.testing.assert_array_equal(
        result.impedance.to(u.ohm_per_km), expected.impedance.to(u.ohm_per_km)
    )
    np.testing.assert_array_equal(
        result.admittance.to(u.s_per_m), expected.admittance.to(u.s_per_m)
    )
    assert result.positive.impedance.resistance.si > 0
    assert electrical.propagation(
        measured, TEMPERATURE, FREQUENCY, u.m(1000)
    ) == electrical.propagation(catalog, TEMPERATURE, FREQUENCY, u.m(1000))
    assert electrical.gmr(specified(TERN), TEMPERATURE, FREQUENCY) == electrical.gmr(
        TERN, TEMPERATURE, FREQUENCY
    )
    with pytest.raises(Missing, match="internal impedance"):
        electrical.parameters(measured, TEMPERATURE, u.hz(50))
    with pytest.raises(Missing, match="internal impedance"):
        electrical.resistance(specified(TERN), u.celsius(20), FREQUENCY)
    with pytest.raises(Missing, match="temperature"):
        geometry.assemble(measured, temperature=u.celsius(35))


def test_documented_span_has_no_substitutions(installed_span: geometry.Assembly) -> None:
    line = installed_span.design
    assert isinstance(line, Line)
    wire, shield = installed_span.wires[0], installed_span.wires[-1]
    assert wire.sag.si == pytest.approx(16.8421088805)
    assert shield.sag.si == pytest.approx(9.3500654786)
    assert shield.radius == u.mm(5.75)
    assert mechanical.weight(shield.conductor) == u.n_per_m(3.9)
    assert len(electrical.wires(line, TEMPERATURE)) == 20
    assert len(electrical.admittance(line, TEMPERATURE, FREQUENCY)) == 3
    with pytest.raises(Missing, match="internal impedance"):
        electrical.parameters(line, TEMPERATURE, FREQUENCY)
    with pytest.raises(Missing, match="strand construction"):
        mechanical.strength(shield.conductor)
    with pytest.raises(Missing, match="strand construction"):
        mechanical.stiffness(wire.conductor)
    assert sum(isinstance(i.fitting, Spacer) for i in installed_span.items) == 21
    assert sum(isinstance(i.fitting, Damper) for i in installed_span.items) == 8


def test_wire_measurements_are_valid_and_unique() -> None:
    wire = specified(TERN)
    with pytest.raises(ValueError, match="duplicate"):
        replace(wire, internal=wire.internal * 2)
    with pytest.raises(ValueError, match="diameter"):
        replace(wire, diameter=u.mm(0))
    with pytest.raises(ValueError, match="weight"):
        replace(wire, weight=u.n_per_m(float("nan")))
    with pytest.raises(ValueError, match="reactance"):
        replace(wire.internal[0], frequency=u.hz(0))
