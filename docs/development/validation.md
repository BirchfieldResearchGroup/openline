# Validation

## Catalog

```{openline:validation}
:view: summary
```

## By standard

```{openline:validation}
:view: standards
```

## Line parameters

```{list-table}
:header-rows: 1
:class: openline-table

* - Check
  - Against
  - Where
* - Earth return: [Carson's integral](https://doi.org/10.3311/PPee.7894), homogeneous soil
  - Quadrature; 80-digit reference values
  - `tests/openline/test_earth.py`
* - PSRC line: mutual impedance and capacitance
  - ATP
  - [PSRC example](../examples/emt/psrc.md)
* - Patagotitan, 20 wires at 15 °C and 60 Hz
  - Direct earth integrals and a constrained current solve with the same internal impedances
  - `tests/openline/test_bundles.py`
* - Patagotitan, proposed frame
  - Bolt stacks, solid interference, panel forces, stay equilibrium and 17 trial cases
  - [Patagotitan](../examples/lines/patagotitan.md) and `tests/openline/mechanical`
* - Structural calculations
  - Equilibrium of eccentric bolt and weld groups, a released axial oscillator, soil pressure integration, fatigue cycles and a known rating threshold
  - `tests/openline/mechanical/test_design.py`
* - IEEE 738 rating
  - The standard's three benchmark results
  - [IEEE 738 example](../examples/ratings/ieee738.md)
```

## Structural verification

Run these commands from the checkout. The tables use the proposed
Patagotitan design. Each sheet is for design review.

```shell
uv run --group validation python tools/validate.py
uv run --extra step --extra reports python tools/studies.py surfaces ground release convergence wind
uv run --extra step --extra reports --extra dxf python tools/patagotitan.py
uv run --extra step --extra reports python tools/sheets.py
uv run --extra render python tools/render.py --details
```

The truss compares two joint translations with the
[OpenSeesPy example](https://openseespydoc.readthedocs.io/en/latest/src/truss.html)
and six reactions and both translations with an independent PyNite model.
The staggered hole test uses example D.9 of the
[AISC design examples](https://www.aisc.org/globalassets/aisc/university-programs/teaching-aids/first-semester-design-examples.pdf#page=30).

The wind bracket applies to one transverse case with the specified
restraints and a proposed 10 mm mechanical gap between stays and the
discs or rings. The separate soil study assumes toe, shaft and lateral
mobilization at 20, 10 and 25 mm. Release histories cover one second
at two time steps with 2 percent damping at 1 Hz. Mesh comparisons use
two, four and eight subdivisions. These checks do not establish site
loads, soil properties, dielectric performance or a certified rating.
