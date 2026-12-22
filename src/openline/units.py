"""Typed physical quantities stored in SI, with callable unit conversions.

``inch(1.026)`` stores 0.0260604 meters and displays as 26.06 mm.
``awg("4/0")`` returns the diameter of a 4/0 AWG wire."""

import math
from dataclasses import dataclass
from types import get_original_bases
from typing import Any, ClassVar, Self, get_args, get_origin, overload

from openline.records import Record

__all__ = [
    "EPSILON_0",
    "GRAVITY",
    "MU_0",
    "SYMBOLS",
    "Admittance",
    "Ampere",
    "Angle",
    "Area",
    "Attenuation",
    "CharacteristicAdmittance",
    "Conductance",
    "ConductancePerLength",
    "Conversion",
    "CubicMeter",
    "Current",
    "Density",
    "Duration",
    "Elastance",
    "Force",
    "ForcePerLength",
    "Frequency",
    "HeatCapacityPerLength",
    "HeatFlux",
    "Hertz",
    "Impedance",
    "JoulePerKilogramKelvin",
    "JoulePerMeterKelvin",
    "Kelvin",
    "Kilogram",
    "KilogramPerCubicMeter",
    "KilogramPerMeter",
    "Length",
    "Mass",
    "MassPerLength",
    "Meter",
    "MeterFourth",
    "MeterPerFarad",
    "MeterPerSecond",
    "Moment",
    "Newton",
    "NewtonMeter",
    "NewtonMeterPerRadian",
    "NewtonPerMeter",
    "Ohm",
    "OhmMeter",
    "OhmMeterPerKelvin",
    "OhmPerMeter",
    "Pascal",
    "PerKelvin",
    "PhaseConstant",
    "PotentialCoefficient",
    "PowerPerLength",
    "PropagationConstant",
    "Quantity",
    "Radian",
    "Reactance",
    "ReactancePerLength",
    "ReciprocalKelvin",
    "ReciprocalMeter",
    "Resistance",
    "ResistancePerLength",
    "Resistivity",
    "ResistivityPerKelvin",
    "RotationalStiffness",
    "Second",
    "SecondMoment",
    "SectionModulus",
    "Siemens",
    "SiemensPerMeter",
    "SpecificHeat",
    "Speed",
    "SquareMeter",
    "Stress",
    "Susceptance",
    "SusceptancePerLength",
    "Temperature",
    "Unit",
    "Volt",
    "Voltage",
    "Volume",
    "WattPerMeter",
    "WattPerSquareMeter",
    "amperes",
    "aught",
    "awg",
    "celsius",
    "cm",
    "cmil",
    "dan",
    "degrees",
    "equivalent",
    "ft",
    "ft_in",
    "ft_per_s",
    "gauge_number",
    "gpa",
    "hz",
    "in2",
    "inch",
    "j_per_kg_k",
    "j_per_m_k",
    "kcmil",
    "kg",
    "kg_per_km",
    "kg_per_m",
    "kg_per_m3",
    "klbf",
    "km",
    "km_per_uf",
    "kn",
    "kn_m",
    "kn_m_per_rad",
    "kn_per_m",
    "kpa",
    "ksi",
    "kv",
    "lb_per_ft",
    "lb_per_kft",
    "lbf",
    "m",
    "m2",
    "m3",
    "m4",
    "m_per_f",
    "m_per_s",
    "mi",
    "microseconds",
    "mm",
    "mm2",
    "mm3",
    "mm4",
    "mpa",
    "n",
    "n_m",
    "n_m_per_rad",
    "n_per_m",
    "ohm_cmil_per_ft",
    "ohm_m",
    "ohm_mm2_per_m",
    "ohm_mm2_per_m_k",
    "ohm_per_kft",
    "ohm_per_km",
    "ohm_per_m",
    "ohm_per_mi",
    "ohms",
    "per_kelvin",
    "per_km",
    "per_m",
    "psi",
    "s_per_m",
    "seconds",
    "siemens",
    "us_per_km",
    "w_per_ft2",
    "w_per_m",
    "w_per_m2",
]

_INCH, _FOOT, _MILE, _POUND = 0.0254, 0.3048, 1609.344, 0.45359237  # exact
GRAVITY = 9.80665  # m/s2: standard gravity, exact
MU_0 = 1.25663706127e-6  # N/A2: the vacuum's magnetic permeability, CODATA 2022 (NIST)
_LIGHT = 299_792_458.0  # m/s: the speed of light in vacuum, exact
EPSILON_0 = 1 / (MU_0 * _LIGHT**2)  # F/m: the vacuum's electric permittivity
_CIRCULAR_MIL = math.pi / 4 * (_INCH / 1000) ** 2


class Unit:
    """An SI unit shared by compatible quantity types, and its symbol.

    Types can share conversions while remaining distinct: resistance and reactance cannot be
    added directly."""

    symbol: ClassVar[str]
    """Its symbol: ``Ω/m``."""


class Meter(Unit):
    """The meter."""

    symbol = "m"


class SquareMeter(Unit):
    """The square meter."""

    symbol = "m²"


class CubicMeter(Unit):
    """The cubic meter."""

    symbol = "m³"


class MeterFourth(Unit):
    """Meter to the fourth power."""

    symbol = "m⁴"


class NewtonMeter(Unit):
    """Newton meter."""

    symbol = "N m"


class NewtonMeterPerRadian(Unit):
    """Newton meter per radian."""

    symbol = "N m/rad"


class Kilogram(Unit):
    """The kilogram."""

    symbol = "kg"


class KilogramPerMeter(Unit):
    """The kilogram per meter."""

    symbol = "kg/m"


class NewtonPerMeter(Unit):
    """The newton per meter."""

    symbol = "N/m"


class Newton(Unit):
    """The newton."""

    symbol = "N"


class Ohm(Unit):
    """The ohm."""

    symbol = "Ω"


class OhmPerMeter(Unit):
    """The ohm per meter."""

    symbol = "Ω/m"


class OhmMeter(Unit):
    """The ohm meter."""

    symbol = "Ω·m"


class OhmMeterPerKelvin(Unit):
    """The ohm meter per kelvin."""

    symbol = "Ω·m/K"


class ReciprocalKelvin(Unit):
    """The reciprocal kelvin."""

    symbol = "1/K"


class Pascal(Unit):
    """The pascal."""

    symbol = "Pa"


class SiemensPerMeter(Unit):
    """The siemens per meter."""

    symbol = "S/m"


class Siemens(Unit):
    """The siemens."""

    symbol = "S"


class ReciprocalMeter(Unit):
    """The reciprocal meter."""

    symbol = "1/m"


class Second(Unit):
    """The second."""

    symbol = "s"


class MeterPerFarad(Unit):
    """The meter per farad."""

    symbol = "m/F"


class Kelvin(Unit):
    """The kelvin."""

    symbol = "K"


class Hertz(Unit):
    """The hertz."""

    symbol = "Hz"


class Ampere(Unit):
    """The ampere."""

    symbol = "A"


class Volt(Unit):
    """The volt."""

    symbol = "V"


class MeterPerSecond(Unit):
    """The meter per second."""

    symbol = "m/s"


class Radian(Unit):
    """The radian."""

    symbol = "rad"


class WattPerSquareMeter(Unit):
    """The watt per square meter."""

    symbol = "W/m²"


class WattPerMeter(Unit):
    """The watt per meter."""

    symbol = "W/m"


class KilogramPerCubicMeter(Unit):
    """The kilogram per cubic meter."""

    symbol = "kg/m³"


class JoulePerKilogramKelvin(Unit):
    """The joule per kilogram kelvin."""

    symbol = "J/(kg·K)"


class JoulePerMeterKelvin(Unit):
    """The joule per meter kelvin."""

    symbol = "J/(m·K)"


class Quantity[U: Unit](Record, kw_only=False):
    """A quantity in SI, of one kind, measured in the SI unit ``U``: it adds to and compares with
    its own kind, scales by a number, and divided by its own kind gives a number. It prints in a
    unit that fits it, ``28.14 mm``, takes a format for that number, ``f"{d:.1f}"`` is
    ``28.1 mm``, and reads in any unit of ``U``: ``d.to(inch)``, and a reactance in
    ``ohm_per_kft`` as a resistance does."""

    si: float
    """The value in SI."""

    dimension: ClassVar[type[Unit]]
    """SI unit shared by all compatible quantity types."""

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        for base in get_original_bases(cls):
            if get_origin(base) is Quantity:
                (cls.dimension,) = get_args(base)

    def to(self, unit: "Conversion[Quantity[U]]") -> float:
        """Read the quantity in a compatible unit, e.g. ``DRAKE.diameter.to(inch)``."""
        self._check_dimension(unit.quantity)
        return (self.si - unit.offset) / unit.scale

    @classmethod
    def of(cls, other: "Quantity[U]") -> Self:
        """Express another quantity of the same dimension as this kind."""
        cls._check_dimension(type(other))
        return cls(other.si)

    @classmethod
    def _check_dimension(cls, other: "type[Quantity[Any]]") -> None:
        if cls.dimension is not other.dimension:
            raise TypeError(
                f"{cls.__name__} uses {cls.dimension.symbol}, "
                f"{other.__name__} uses {other.dimension.symbol}"
            )

    def _of(self, other: Self) -> float:
        """Another quantity's value, if it is of this kind."""
        if type(other) is not type(self):
            raise TypeError(f"{type(other).__name__} is not {type(self).__name__}")
        return other.si

    def _shown(self) -> "Conversion[Quantity[U]]":
        """The unit it prints in."""
        raise NotImplementedError

    def __add__(self, other: Self) -> Self:
        return type(self)(self.si + self._of(other))

    def __sub__(self, other: Self) -> Self:
        return type(self)(self.si - self._of(other))

    def __mul__(self, factor: float) -> Self:
        if isinstance(factor, Quantity):
            raise TypeError(f"{type(self).__name__} scales only by a number")
        return type(self)(self.si * factor)

    __rmul__ = __mul__

    @overload
    def __truediv__(self, other: Self) -> float: ...
    @overload
    def __truediv__(self, other: float) -> Self: ...
    def __truediv__(self, other: Self | float) -> Self | float:
        if isinstance(other, Quantity):
            return self.si / self._of(other)
        return type(self)(self.si / other)

    def __neg__(self) -> Self:
        return type(self)(-self.si)

    def __abs__(self) -> Self:
        return type(self)(abs(self.si))

    def __lt__(self, other: Self) -> bool:
        return self.si < self._of(other)

    def __le__(self, other: Self) -> bool:
        return self.si <= self._of(other)

    def __gt__(self, other: Self) -> bool:
        return self.si > self._of(other)

    def __ge__(self, other: Self) -> bool:
        return self.si >= self._of(other)

    def __format__(self, spec: str) -> str:
        """Its number, then its unit's symbol: after a space, but a degree of angle's, which SI
        writes against the number, ``90°``."""
        unit = self._shown()
        text = unit.symbol
        return f"{format(self.to(unit), spec or '.4g')}{'' if text == '°' else ' '}{text}"

    def __str__(self) -> str:
        return format(self, "")

    def __repr__(self) -> str:
        unit = self._shown()
        return f"{_NAMES[unit]}({self.to(unit):.6g})"


@dataclass(frozen=True, slots=True)
class Conversion[Q: Quantity[Any]]:
    """A callable unit definition. Its SI value is the input times the scale plus the offset."""

    quantity: type[Q]
    symbol: str
    description: str
    scale: float = 1.0
    offset: float = 0.0

    def __post_init__(self) -> None:
        if not math.isfinite(self.scale) or self.scale <= 0 or not math.isfinite(self.offset):
            raise ValueError("a unit needs a positive finite scale and a finite offset")

    def __call__(self, value: float) -> Q:
        return self.quantity(value * self.scale + self.offset)


class Length(Quantity[Meter]):
    """A length: 28.14 mm, or from a meter on, 300 m."""

    def _shown(self) -> Conversion[Quantity[Meter]]:
        return mm if 0 < abs(self.si) < 1 else m


m = Conversion(Length, "m", "Meters")
km = Conversion(Length, "km", "Kilometers", 1000)
mi = Conversion(Length, "mi", "Miles", _MILE)
cm = Conversion(Length, "cm", "Centimeters", 1e-2)
mm = Conversion(Length, "mm", "Millimeters", 1e-3)
inch = Conversion(Length, "in", "Inches", _INCH)
ft = Conversion(Length, "ft", "Feet", _FOOT)


def ft_in(feet: float, inches: float) -> Length:
    """A length given in feet and inches, 12'-6": ``ft_in(12, 6)``."""
    return Length(feet * _FOOT + inches * _INCH)


def awg(gauge: str) -> Length:
    """The diameter an AWG gauge defines (ASTM B258): ``awg("4")``, ``awg("4/0")``."""
    diameter = 0.127e-3 * math.pow(92, (36 - gauge_number(gauge)) / 39)
    return Length(diameter)


def gauge_number(text: str) -> int:
    """An AWG gauge as a number: 6, or 4/0, which is -3."""
    zeros = text.removesuffix("/0")
    return int(text) if zeros == text else 1 - int(zeros)


def aught(gauge: int) -> str:
    """An AWG gauge as written: -3 is 4/0."""
    return f"{1 - gauge}/0" if gauge < 1 else str(gauge)


class Area(Quantity[SquareMeter]):
    """An area: 468.6 mm²."""

    def _shown(self) -> Conversion[Quantity[SquareMeter]]:
        return mm2


m2 = Conversion(Area, "m²", "Square meters")
mm2 = Conversion(Area, "mm²", "Square millimeters", 1e-6)
in2 = Conversion(Area, "in²", "Square inches", _INCH**2)
cmil = Conversion(Area, "cmil", "Circular mils", _CIRCULAR_MIL)
kcmil = Conversion(Area, "kcmil", "Thousands of circular mils", 1000 * _CIRCULAR_MIL)


def equivalent(area: Area, count: int) -> Length:
    """The diameter of a round wire of one of ``count`` wires' share of ``area``: a formed wire's
    equivalent diameter (IEC 62219, 3.5)."""
    return Length(math.sqrt(4 * area.si / (math.pi * count)))


class Volume(Quantity[CubicMeter]):
    """Volume in m³."""

    def _shown(self) -> Conversion[Quantity[CubicMeter]]:
        return m3


m3 = Conversion(Volume, "m³", "Cubic meters")


class SectionModulus(Quantity[CubicMeter]):
    """Second moment divided by extreme fiber distance."""

    def _shown(self) -> Conversion[Quantity[CubicMeter]]:
        return mm3


mm3 = Conversion(SectionModulus, "mm³", "Cubic millimeters", 1e-9)


class SecondMoment(Quantity[MeterFourth]):
    """Second moment of area or torsion constant."""

    def _shown(self) -> Conversion[Quantity[MeterFourth]]:
        return mm4


m4 = Conversion(SecondMoment, "m⁴", "Meters to the fourth power")
mm4 = Conversion(SecondMoment, "mm⁴", "Millimeters to the fourth power", 1e-12)


class Mass(Quantity[Kilogram]):
    """Mass in kilograms."""

    def _shown(self) -> Conversion[Quantity[Kilogram]]:
        return kg


kg = Conversion(Mass, "kg", "Kilograms")


class MassPerLength(Quantity[KilogramPerMeter]):
    """A mass per length: 1.627 kg/m."""

    def _shown(self) -> Conversion[Quantity[KilogramPerMeter]]:
        return kg_per_m


kg_per_m = Conversion(MassPerLength, "kg/m", "Kilograms per meter")
kg_per_km = Conversion(MassPerLength, "kg/km", "Kilograms per kilometer", 1e-3)
lb_per_ft = Conversion(MassPerLength, "lb/ft", "Pounds per foot", _POUND / _FOOT)
lb_per_kft = Conversion(
    MassPerLength, "lb/kft", "Pounds per thousand feet", _POUND / (1000 * _FOOT)
)


class ForcePerLength(Quantity[NewtonPerMeter]):
    """A force per length, such as a weight: 15.95 N/m."""

    def _shown(self) -> Conversion[Quantity[NewtonPerMeter]]:
        return n_per_m


n_per_m = Conversion(ForcePerLength, "N/m", "Newtons per meter")
kn_per_m = Conversion(ForcePerLength, "kN/m", "Kilonewtons per meter", 1000)


class Moment(Quantity[NewtonMeter]):
    """Moment of a force."""

    def _shown(self) -> Conversion[Quantity[NewtonMeter]]:
        return kn_m


n_m = Conversion(Moment, "N m", "Newton meters")
kn_m = Conversion(Moment, "kN m", "Kilonewton meters", 1000)


class RotationalStiffness(Quantity[NewtonMeterPerRadian]):
    """Moment per unit rotation."""

    def _shown(self) -> Conversion[Quantity[NewtonMeterPerRadian]]:
        return kn_m_per_rad


n_m_per_rad = Conversion(RotationalStiffness, "N m/rad", "Newton meters per radian")
kn_m_per_rad = Conversion(RotationalStiffness, "kN m/rad", "Kilonewton meters per radian", 1000)


class Force(Quantity[Newton]):
    """A force: 140.1 kN."""

    def _shown(self) -> Conversion[Quantity[Newton]]:
        return kn


n = Conversion(Force, "N", "Newtons")
dan = Conversion(Force, "daN", "Decanewtons", 10)
kn = Conversion(Force, "kN", "Kilonewtons", 1e3)
lbf = Conversion(Force, "lbf", "Pounds-force, under standard gravity", _POUND * GRAVITY)
klbf = Conversion(
    Force, "klbf", "Thousands of pounds-force, under standard gravity", 1000 * _POUND * GRAVITY
)


class Stress(Quantity[Pascal]):
    """A stress, or a modulus of elasticity: 68 GPa."""

    def _shown(self) -> Conversion[Quantity[Pascal]]:
        return kpa if 0 < abs(self.si) < 1e5 else gpa


kpa = Conversion(Stress, "kPa", "Kilopascals", 1e3)
mpa = Conversion(Stress, "MPa", "Megapascals, newtons per square millimeter", 1e6)
gpa = Conversion(Stress, "GPa", "Gigapascals", 1e9)
psi = Conversion(
    Stress,
    "psi",
    "Pounds-force per square inch, under standard gravity",
    _POUND * GRAVITY / _INCH**2,
)
ksi = Conversion(Stress, "ksi", "Thousands of pounds-force per square inch", 1000 * psi.scale)


class ResistancePerLength(Quantity[OhmPerMeter]):
    """A resistance per length: 0.07015 Ω/km."""

    def _shown(self) -> Conversion[Quantity[OhmPerMeter]]:
        return ohm_per_km


ohm_per_m = Conversion(ResistancePerLength, "Ω/m", "Ohms per meter")
ohm_per_km = Conversion(ResistancePerLength, "Ω/km", "Ohms per kilometer", 1e-3)
ohm_per_kft = Conversion(ResistancePerLength, "Ω/kft", "Ohms per thousand feet", 1 / (1000 * _FOOT))
ohm_per_mi = Conversion(ResistancePerLength, "Ω/mi", "Ohms per mile", 1 / _MILE)


class ReactancePerLength(Quantity[OhmPerMeter]):
    """A reactance per length: 0.2483 Ω/km. It reads in the units of a resistance per length:
    ``x.to(ohm_per_kft)``."""

    def _shown(self) -> Conversion[Quantity[OhmPerMeter]]:
        return ohm_per_km


class Impedance(Record, kw_only=False):
    r"""An impedance per length, :math:`z`: its resistance, :math:`\mathrm{Re}\,z`, and its
    reactance, :math:`\mathrm{Im}\,z`. It prints as ``0.08559 + j0.01744 Ω/km``."""

    resistance: ResistancePerLength
    """The resistance."""
    reactance: ReactancePerLength
    """The reactance."""

    def to(self, unit: Conversion[Quantity[OhmPerMeter]]) -> complex:
        """Complex impedance per length in the requested unit."""
        return complex(self.resistance.to(unit), self.reactance.to(unit))

    def __str__(self) -> str:
        r, x = self.resistance.to(ohm_per_km), self.reactance.to(ohm_per_km)
        return _complex(r, x, ohm_per_km)


class Resistance(Quantity[Ohm]):
    """Resistance in ohms."""

    def _shown(self) -> Conversion[Quantity[Ohm]]:
        return ohms


ohms = Conversion(Resistance, "Ω", "Ohms")


class Reactance(Quantity[Ohm]):
    """Reactance in ohms."""

    def _shown(self) -> Conversion[Quantity[Ohm]]:
        return ohms


class ConductancePerLength(Quantity[SiemensPerMeter]):
    """A conductance per length: 0.01 µS/km."""

    def _shown(self) -> Conversion[Quantity[SiemensPerMeter]]:
        return us_per_km


s_per_m = Conversion(ConductancePerLength, "S/m", "Siemens per meter")
us_per_km = Conversion(ConductancePerLength, "µS/km", "Microsiemens per kilometer", 1e-9)


class SusceptancePerLength(Quantity[SiemensPerMeter]):
    """A susceptance per length: 3.315 µS/km. It reads in the units of a conductance per length:
    ``b.to(us_per_km)``."""

    def _shown(self) -> Conversion[Quantity[SiemensPerMeter]]:
        return us_per_km


class Admittance(Record, kw_only=False):
    r"""An admittance per length, :math:`y`: its conductance, :math:`\mathrm{Re}\,y`, and its
    susceptance, :math:`\mathrm{Im}\,y`. It prints as ``0 + j3.315 µS/km``."""

    conductance: ConductancePerLength
    """The conductance."""
    susceptance: SusceptancePerLength
    """The susceptance."""

    def to(self, unit: Conversion[Quantity[SiemensPerMeter]]) -> complex:
        """Complex admittance per length in the requested unit."""
        return complex(self.conductance.to(unit), self.susceptance.to(unit))

    def __str__(self) -> str:
        g, b = self.conductance.to(us_per_km), self.susceptance.to(us_per_km)
        return _complex(g, b, us_per_km)


class Conductance(Quantity[Siemens]):
    """Conductance in siemens."""

    def _shown(self) -> Conversion[Quantity[Siemens]]:
        return siemens


siemens = Conversion(Conductance, "S", "Siemens")


class Susceptance(Quantity[Siemens]):
    """Susceptance in siemens."""

    def _shown(self) -> Conversion[Quantity[Siemens]]:
        return siemens


class CharacteristicAdmittance(Record, kw_only=False):
    """Complex characteristic admittance, in siemens."""

    conductance: Conductance
    """Real part."""
    susceptance: Susceptance
    """Imaginary part."""

    def to(self, unit: Conversion[Quantity[Siemens]]) -> complex:
        """Complex characteristic admittance in the requested unit."""
        return complex(self.conductance.to(unit), self.susceptance.to(unit))

    def __str__(self) -> str:
        return _complex(self.conductance.si, self.susceptance.si, siemens)


class Attenuation(Quantity[ReciprocalMeter]):
    """Modal attenuation in nepers per meter."""

    def _shown(self) -> Conversion[Quantity[ReciprocalMeter]]:
        return per_km


per_m = Conversion(Attenuation, "1/m", "Per meter")
per_km = Conversion(Attenuation, "1/km", "Per kilometer", 1 / 1000)


class PhaseConstant(Quantity[ReciprocalMeter]):
    """Modal phase constant in radians per meter."""

    def _shown(self) -> Conversion[Quantity[ReciprocalMeter]]:
        return per_km


class PropagationConstant(Record, kw_only=False):
    """Modal propagation constant: attenuation plus j times phase constant."""

    attenuation: Attenuation
    """Real part, in nepers per unit length."""
    phase: PhaseConstant
    """Imaginary part, in radians per unit length."""

    def to(self, unit: Conversion[Quantity[ReciprocalMeter]]) -> complex:
        """Complex propagation constant in the requested reciprocal-length unit."""
        return complex(self.attenuation.to(unit), self.phase.to(unit))

    def __str__(self) -> str:
        return _complex(self.attenuation.to(per_km), self.phase.to(per_km), per_km)


class Duration(Quantity[Second]):
    """Elapsed seconds stored as a float, including submicrosecond delays."""

    def _shown(self) -> Conversion[Quantity[Second]]:
        return microseconds


seconds = Conversion(Duration, "s", "Seconds")
microseconds = Conversion(Duration, "µs", "Microseconds", 1e-6)


class Elastance(Quantity[MeterPerFarad]):
    """An elastance: the voltage a charge per length gives, a capacitance per length's
    reciprocal: 145.2 km/µF."""

    def _shown(self) -> Conversion[Quantity[MeterPerFarad]]:
        return km_per_uf


m_per_f = Conversion(Elastance, "m/F", "Meters per farad")
km_per_uf = Conversion(Elastance, "km/µF", "Kilometers per microfarad", 1e9)


class PotentialCoefficient(Record, kw_only=False):
    r"""A potential coefficient, :math:`p`: the voltage on a wire per charge per length on another,
    or on itself, its part in phase with the charge, :math:`\mathrm{Re}\,p`, and its part in
    quadrature, :math:`\mathrm{Im}\,p`, of the earth's losses. It prints as
    ``145.2 + j0 km/µF``."""

    real: Elastance
    """The part in phase."""
    imaginary: Elastance
    """The part in quadrature."""

    def to(self, unit: Conversion[Quantity[MeterPerFarad]]) -> complex:
        """Complex potential coefficient in the requested unit."""
        return complex(self.real.to(unit), self.imaginary.to(unit))

    def __str__(self) -> str:
        p, q = self.real.to(km_per_uf), self.imaginary.to(km_per_uf)
        return _complex(p, q, km_per_uf)


class Resistivity(Quantity[OhmMeter]):
    """A resistivity: a metal's 0.02826 Ω·mm²/m, or from an ohm meter on, the earth's
    100 Ω·m."""

    def _shown(self) -> Conversion[Quantity[OhmMeter]]:
        return ohm_mm2_per_m if abs(self.si) < 1 else ohm_m


ohm_m = Conversion(Resistivity, "Ω·m", "Ohm meters")
ohm_cmil_per_ft = Conversion(
    Resistivity, "Ω·cmil/ft", "Ohm circular mils per foot", _CIRCULAR_MIL / _FOOT
)
ohm_mm2_per_m = Conversion(Resistivity, "Ω·mm²/m", "Ohm square millimeters per meter", 1e-6)


class ResistivityPerKelvin(Quantity[OhmMeterPerKelvin]):
    """How much a resistivity rises per kelvin: 0.0001139 Ω·mm²/(m·K)."""

    def _shown(self) -> Conversion[Quantity[OhmMeterPerKelvin]]:
        return ohm_mm2_per_m_k


ohm_mm2_per_m_k = Conversion(
    ResistivityPerKelvin, "Ω·mm²/(m·K)", "Ohm square millimeters per meter, per kelvin", 1e-6
)


class PerKelvin(Quantity[ReciprocalKelvin]):
    """A rate of change with temperature, such as a temperature coefficient: 0.00403 1/K."""

    def _shown(self) -> Conversion[Quantity[ReciprocalKelvin]]:
        return per_kelvin


per_kelvin = Conversion(PerKelvin, "1/K", "Per kelvin")


class Temperature(Quantity[Kelvin]):
    """A temperature: 75 °C. Temperatures compare, but neither add nor subtract: their scale
    starts from absolute zero, not from 0 °C."""

    def _shown(self) -> Conversion[Quantity[Kelvin]]:
        return celsius

    def __add__(self, other: Self) -> Self:
        raise TypeError("temperatures don't add")

    def __sub__(self, other: Self) -> Self:
        raise TypeError("temperatures don't subtract; read each in celsius")


celsius = Conversion(Temperature, "°C", "Degrees Celsius", offset=273.15)


class Frequency(Quantity[Hertz]):
    """A frequency: 60 Hz."""

    def _shown(self) -> Conversion[Quantity[Hertz]]:
        return hz


hz = Conversion(Frequency, "Hz", "Hertz")


class Current(Quantity[Ampere]):
    """An electric current: 1025 A."""

    def _shown(self) -> Conversion[Quantity[Ampere]]:
        return amperes


amperes = Conversion(Current, "A", "Amperes")


class Voltage(Quantity[Volt]):
    """A voltage, such as a line's between phases: 380 kV."""

    def _shown(self) -> Conversion[Quantity[Volt]]:
        return kv


kv = Conversion(Voltage, "kV", "Kilovolts", 1e3)


class Speed(Quantity[MeterPerSecond]):
    """A speed, such as the wind's: 0.61 m/s."""

    def _shown(self) -> Conversion[Quantity[MeterPerSecond]]:
        return m_per_s


m_per_s = Conversion(Speed, "m/s", "Meters per second")
ft_per_s = Conversion(Speed, "ft/s", "Feet per second", _FOOT)


class Angle(Quantity[Radian]):
    """An angle: 90°."""

    def _shown(self) -> Conversion[Quantity[Radian]]:
        return degrees


degrees = Conversion(Angle, "°", "Degrees", math.pi / 180)


class HeatFlux(Quantity[WattPerSquareMeter]):
    """A heat flux, such as the sun's on a surface: 1000 W/m²."""

    def _shown(self) -> Conversion[Quantity[WattPerSquareMeter]]:
        return w_per_m2


w_per_m2 = Conversion(HeatFlux, "W/m²", "Watts per square meter")
w_per_ft2 = Conversion(HeatFlux, "W/ft²", "Watts per square foot", 1 / _FOOT**2)


class PowerPerLength(Quantity[WattPerMeter]):
    """A power per length, such as a conductor's heat gain or loss: 39.1 W/m."""

    def _shown(self) -> Conversion[Quantity[WattPerMeter]]:
        return w_per_m


w_per_m = Conversion(PowerPerLength, "W/m", "Watts per meter")


class Density(Quantity[KilogramPerCubicMeter]):
    """A density: 2703 kg/m³."""

    def _shown(self) -> Conversion[Quantity[KilogramPerCubicMeter]]:
        return kg_per_m3


kg_per_m3 = Conversion(Density, "kg/m³", "Kilograms per cubic meter")


class SpecificHeat(Quantity[JoulePerKilogramKelvin]):
    """A heat capacity per mass: 955 J/(kg·K)."""

    def _shown(self) -> Conversion[Quantity[JoulePerKilogramKelvin]]:
        return j_per_kg_k


j_per_kg_k = Conversion(SpecificHeat, "J/(kg·K)", "Joules per kilogram kelvin")


class HeatCapacityPerLength(Quantity[JoulePerMeterKelvin]):
    """A heat capacity per length, a conductor's: 1310 J/(m·K)."""

    def _shown(self) -> Conversion[Quantity[JoulePerMeterKelvin]]:
        return j_per_m_k


j_per_m_k = Conversion(HeatCapacityPerLength, "J/(m·K)", "Joules per meter kelvin")


_NAMES = {unit: name for name, unit in globals().items() if isinstance(unit, Conversion)}
SYMBOLS: dict[str, Conversion[Quantity[Any]]] = {unit.symbol: unit for unit in _NAMES}
"""Callable unit definitions indexed by their printed symbols."""


def _complex(real: float, imaginary: float, unit: Conversion[Quantity[Any]]) -> str:
    """A complex value in a unit, ``0.08559 + j0.01744 Ω/km``: four figures of its larger
    part, and the smaller to the same place."""
    larger = max(abs(real), abs(imaginary))
    if larger:
        place = 3 - math.floor(math.log10(larger))
        real, imaginary = round(real, place) + 0.0, round(imaginary, place) + 0.0
    return f"{real:.4g} {'-' if imaginary < 0 else '+'} j{abs(imaginary):.4g} {unit.symbol}"
