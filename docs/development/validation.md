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
  - Cut and sleeve geometry, load transfer at both faces, stay equilibrium and stiffness, and 17 proposed static cases
  - [Patagotitan](../examples/lines/patagotitan.md) and `tests/openline/mechanical`
* - IEEE 738 rating
  - The standard's three benchmark results
  - [IEEE 738 example](../examples/ratings/ieee738.md)
```
