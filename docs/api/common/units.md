# Units

Use `.to(unit)` to convert a scalar quantity to a float, an impedance or admittance to a
complex number, or a phase matrix to a complex NumPy array. Each callable unit exposes its
printed symbol, such as `inch.symbol`. Conversion requires the same SI dimension.
For example, `Reactance.of(ohms(4))` is valid because both quantities are measured in ohms.

```{openline:units}
```
